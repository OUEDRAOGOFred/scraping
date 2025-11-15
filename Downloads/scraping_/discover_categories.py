#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Script INTELLIGENT - Découvre automatiquement les catégories depuis le menu
"""

import requests
from bs4 import BeautifulSoup
import json
import re
from urllib.parse import urljoin

BASE_URL = "https://www.lobservateur.bf"

def discover_categories():
    """Découvre toutes les catégories depuis la page d'accueil."""
    print("Découverte des catégories...")
    
    response = requests.get(BASE_URL, headers={'User-Agent': 'Mozilla/5.0'})
    soup = BeautifulSoup(response.content, 'html.parser')
    
    categories = {}
    
    # Chercher dans tout le HTML les liens vers des catégories
    for a in soup.find_all('a', href=True):
        href = a['href']
        text = a.get_text().strip().upper()
        
        # Filtrer les liens de catégories
        if 'option=com_k2' in href and ('itemlist' in href or 'category' in href):
            full_url = urljoin(BASE_URL, href)
            
            # Identifier les catégories principales
            if any(keyword in text for keyword in ['POLITIQUE', 'SOCIÉTÉ', 'SOCIETE', 'SPORTS', 'SPORT', 
                                                     'CULTURE', 'ARTS', 'EDITORIAL', 'EDITO', 'TECH']):
                # Nettoyer le nom
                clean_name = text.strip()
                if clean_name and clean_name not in ['#', '', 'MENU']:
                    if clean_name not in categories:
                        categories[clean_name] = []
                    if full_url not in categories[clean_name]:
                        categories[clean_name].append(full_url)
    
    # Afficher les découvertes
    print("\n" + "="*80)
    print("CATÉGORIES DÉCOUVERTES:")
    print("="*80)
    for cat, urls in categories.items():
        print(f"\n{cat}:")
        for url in urls:
            print(f"  - {url}")
    
    return categories

if __name__ == "__main__":
    cats = discover_categories()
    
    # Sauvegarder
    with open('categories_discovered.json', 'w', encoding='utf-8') as f:
        json.dump(cats, f, ensure_ascii=False, indent=2)
    
    print("\n✓ Sauvegardé dans categories_discovered.json")
