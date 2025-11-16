#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
🔍 SYSTÈME DE VEILLE AUTOMATIQUE - L'OBSERVATEUR PAALGA
Scrape uniquement les nouveaux articles après la dernière date du CSV
"""

import requests
from bs4 import BeautifulSoup
import pandas as pd
import re
import html
import time
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed
from tqdm import tqdm
import os

# ==============================================================================
# CONFIGURATION
# ==============================================================================

BASE_URL = "https://www.lobservateur.bf"
FICHIER_VEILLE = "veille_observateur.csv"

# Catégories à surveiller (pagination page 1)
CATEGORIES = {
    "POLITIQUE": "/itemlist/category/6-politique?limitstart=0",
    "SOCIÉTÉ": "/itemlist/category/9-societe?limitstart=0",
    "SPORTS": "/itemlist/category/13-sports?limitstart=0",
    "EDITORIAL": "/itemlist/category/17-editorial?limitstart=0",
    "ARTS & CULTURE": "/itemlist/category/22-arts-culture?limitstart=0"
}

ARTICLES_MAX_PAR_CATEGORIE = 20  # Scraper seulement les 20 premiers (récents)
MAX_WORKERS = 10
TIMEOUT = 20

HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
}

# ==============================================================================
# FONCTIONS DE PARSING DE DATE
# ==============================================================================

MOIS_FR = {
    'janvier': 1, 'février': 2, 'mars': 3, 'avril': 4,
    'mai': 5, 'juin': 6, 'juillet': 7, 'août': 8,
    'septembre': 9, 'octobre': 10, 'novembre': 11, 'décembre': 12
}

JOURS_FR = ['lundi', 'mardi', 'mercredi', 'jeudi', 'vendredi', 'samedi', 'dimanche']

def parser_date_observateur(date_str):
    """
    Parse une date du format L'Observateur Paalga
    Supporte: "Mardi, 12 novembre 2024", "2025-09-30" (ISO)
    Retourne un objet datetime ou None
    """
    if not date_str or pd.isna(date_str):
        return None
    
    try:
        # Essayer d'abord le format ISO (YYYY-MM-DD)
        if '-' in str(date_str) and len(str(date_str).split('-')) == 3:
            return pd.to_datetime(date_str, errors='coerce').to_pydatetime()
        
        # Nettoyer la chaîne pour format français
        date_str = str(date_str).strip().lower()
        
        # Supprimer le jour de la semaine et la virgule
        for jour in JOURS_FR:
            date_str = date_str.replace(jour + ',', '').replace(jour, '').strip()
        
        # Supprimer les virgules restantes
        date_str = date_str.replace(',', '').strip()
        
        # Remplacer "1er" par "1"
        date_str = date_str.replace('1er', '1')
        
        # Extraire: jour mois année
        parts = date_str.split()
        if len(parts) >= 3:
            jour = int(parts[0])
            mois_nom = parts[1]
            annee = int(parts[2])
            
            if mois_nom in MOIS_FR:
                mois = MOIS_FR[mois_nom]
                return datetime(annee, mois, jour)
    except:
        pass
    
    return None

# ==============================================================================
# FONCTION: EXTRAIRE URLs
# ==============================================================================

def extraire_urls_categorie(url_categorie, nom_categorie, max_articles=20):
    """Extrait les URLs d'articles récents d'une catégorie"""
    urls_trouvees = []
    
    try:
        response = requests.get(url_categorie, headers=HEADERS, timeout=TIMEOUT)
        response.raise_for_status()
        soup = BeautifulSoup(response.content, 'lxml')
        
        # Chercher TOUS les liens contenant /item/
        all_links = soup.find_all('a', href=True)
        for link in all_links:
            href = link.get('href', '')
            
            # Chercher les liens d'articles (/item/...)
            if '/item/' in href:
                # Construire l'URL complète
                if href.startswith('http'):
                    url_complete = href
                elif href.startswith('/'):
                    url_complete = BASE_URL + href
                else:
                    url_complete = BASE_URL + '/' + href
                
                # Éviter les doublons
                if url_complete not in urls_trouvees:
                    urls_trouvees.append(url_complete)
                
                if len(urls_trouvees) >= max_articles:
                    break
    except Exception as e:
        print(f"    ⚠️  Erreur sur {nom_categorie}: {e}")
    
    return urls_trouvees[:max_articles]

# ==============================================================================
# FONCTION: EXTRAIRE ARTICLE
# ==============================================================================

def extraire_details_article(url, categorie):
    """Extrait toutes les informations d'un article de L'Observateur Paalga"""
    try:
        response = requests.get(url, headers=HEADERS, timeout=TIMEOUT)
        response.raise_for_status()
        soup = BeautifulSoup(response.content, 'lxml')
        
        article = {
            'url': url,
            'categorie': categorie,
            'titre': '',
            'date': '',
            'auteur': '',
            'contenu': '',
            'image_url': ''
        }
        
        # TITRE
        title_elem = soup.find('h2', class_='itemTitle')
        if title_elem:
            titre_brut = title_elem.get_text(strip=True)
            titre_brut = html.unescape(titre_brut)
            titre_brut = re.sub(r'\s+', ' ', titre_brut)
            article['titre'] = titre_brut.strip()
        
        if not article['titre']:
            article['titre'] = 'Sans titre'
        
        # DATE
        date_elem = soup.find('dd', class_='published')
        if date_elem:
            date_brute = date_elem.get_text(strip=True)
            article['date'] = date_brute
        
        # AUTEUR
        author_elem = soup.find('dd', class_='createdby')
        if author_elem:
            auteur_brut = author_elem.get_text(strip=True)
            auteur_brut = auteur_brut.replace('Écrit par', '').strip()
            article['auteur'] = auteur_brut
        
        # CONTENU
        content_elem = soup.find('div', class_='itemFullText')
        if content_elem:
            paragraphes = content_elem.find_all('p')
            textes = []
            for p in paragraphes:
                texte = p.get_text(strip=True)
                texte = html.unescape(texte)
                if texte and len(texte) > 30:
                    textes.append(texte)
            if textes:
                article['contenu'] = '\n'.join(textes)
        
        if not article['contenu']:
            # Fallback: tous les paragraphes
            paragraphes = soup.find_all('p')
            article['contenu'] = '\n'.join([html.unescape(p.get_text(strip=True)) 
                                           for p in paragraphes if len(p.get_text(strip=True)) > 30])
        
        # IMAGE
        image_elem = soup.find('div', class_='itemImageBlock')
        if image_elem:
            img = image_elem.find('img')
            if img and img.get('src'):
                image_url = img['src']
                if not image_url.startswith('http'):
                    image_url = BASE_URL + image_url
                article['image_url'] = image_url
        
        return article
    except Exception as e:
        return None

# ==============================================================================
# FONCTION PRINCIPALE: VEILLE
# ==============================================================================

def veille_automatique():
    """
    Système de veille automatique:
    1. Lit la dernière date dans veille_observateur.csv
    2. Scrape les nouveaux articles (date >= dernière date)
    3. Ajoute les nouveaux articles à veille_observateur.csv
    """
    
    print("="*70)
    print("🔍 SYSTÈME DE VEILLE AUTOMATIQUE - L'OBSERVATEUR PAALGA")
    print("="*70)
    
    # 1. LIRE LA DERNIÈRE DATE
    if not os.path.exists(FICHIER_VEILLE):
        print(f"\n⚠️  Fichier {FICHIER_VEILLE} introuvable!")
        print(f"🆕 Création d'un nouveau fichier de veille...")
        
        # Créer le fichier avec les en-têtes
        colonnes = ['url', 'categorie', 'titre', 'date', 'auteur', 'contenu', 'image_url']
        df_vide = pd.DataFrame(columns=colonnes)
        df_vide.to_csv(FICHIER_VEILLE, index=False, encoding='utf-8-sig')
        
        df_existant = df_vide
        date_limite = datetime(2020, 1, 1)
        date_affichage = "Aucune (premier scraping)"
    else:
        df_existant = pd.read_csv(FICHIER_VEILLE, encoding='utf-8-sig')
        print(f"\n📊 Fichier {FICHIER_VEILLE}: {len(df_existant)} articles existants")
        
        # Trouver la dernière date
        dates_parsees = df_existant['date'].apply(parser_date_observateur)
        dates_valides = dates_parsees.dropna()
        
        if len(dates_valides) == 0:
            print("⚠️  Aucune date valide trouvée, scraping de tous les articles récents")
            date_limite = datetime(2020, 1, 1)
            date_affichage = "Aucune"
        else:
            date_limite = dates_valides.max()
            date_affichage = date_limite.strftime('%d %B %Y')
            # Traduire le mois en français
            mois_fr_affichage = {
                'January': 'janvier', 'February': 'février', 'March': 'mars', 'April': 'avril',
                'May': 'mai', 'June': 'juin', 'July': 'juillet', 'August': 'août',
                'September': 'septembre', 'October': 'octobre', 'November': 'novembre', 'December': 'décembre'
            }
            for en, fr in mois_fr_affichage.items():
                date_affichage = date_affichage.replace(en, fr)
    
    print(f"📅 Dernière date dans {FICHIER_VEILLE}: {date_affichage}")
    print(f"🔍 Recherche d'articles >= {date_affichage}\n")
    
    # 2. COLLECTER LES URLs RÉCENTES
    print("🔗 Collecte des URLs récentes...\n")
    urls_par_categorie = {}
    
    for nom_categorie, url_categorie_relative in CATEGORIES.items():
        url_complete = BASE_URL + url_categorie_relative
        print(f"  📂 {nom_categorie}...", end=" ")
        urls = extraire_urls_categorie(url_complete, nom_categorie, ARTICLES_MAX_PAR_CATEGORIE)
        urls_par_categorie[nom_categorie] = urls
        print(f"✅ {len(urls)} URLs")
        time.sleep(1)  # Délai entre les catégories
    
    toutes_les_urls = []
    for urls in urls_par_categorie.values():
        toutes_les_urls.extend(urls)
    
    print(f"\n📊 Total: {len(toutes_les_urls)} URLs à vérifier")
    
    # 3. SCRAPER LES ARTICLES
    print(f"\n📰 Scraping des articles...\n")
    
    tous_les_articles = []
    urls_existantes = set(df_existant['url'].tolist()) if len(df_existant) > 0 else set()
    
    def scraper_article_avec_categorie(url, categorie):
        time.sleep(0.5)
        return extraire_details_article(url, categorie)
    
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        futures = {}
        for categorie, urls in urls_par_categorie.items():
            for url in urls:
                future = executor.submit(scraper_article_avec_categorie, url, categorie)
                futures[future] = (url, categorie)
        
        for future in tqdm(as_completed(futures), total=len(futures), desc="📄 Articles"):
            article = future.result()
            if article:
                tous_les_articles.append(article)
    
    print(f"\n✅ {len(tous_les_articles)} articles scrapés")
    
    # 4. FILTRER LES NOUVEAUX ARTICLES
    print(f"\n🔍 Filtrage des nouveaux articles...\n")
    
    nouveaux_articles = []
    articles_existants = 0
    articles_anciens = 0
    articles_sans_date = 0
    
    for article in tous_les_articles:
        # Déjà dans le CSV?
        if article['url'] in urls_existantes:
            articles_existants += 1
            continue
        
        # Parser la date
        date_article = parser_date_observateur(article['date'])
        
        if date_article is None:
            # Pas de date -> on garde quand même
            articles_sans_date += 1
            nouveaux_articles.append(article)
        elif date_article >= date_limite:
            # Article récent!
            nouveaux_articles.append(article)
        else:
            # Article ancien
            articles_anciens += 1
    
    print(f"  ✅ Nouveaux: {len(nouveaux_articles)}")
    print(f"  ⏭️  Déjà existants: {articles_existants}")
    print(f"  📅 Trop anciens: {articles_anciens}")
    print(f"  ⚠️  Sans date valide: {articles_sans_date}")
    
    # 5. AJOUTER AU CSV
    if len(nouveaux_articles) == 0:
        print(f"\n✅ Aucun nouvel article à ajouter. {FICHIER_VEILLE} est à jour!")
    else:
        df_nouveaux = pd.DataFrame(nouveaux_articles)
        
        # Ordre des colonnes
        colonnes_ordre = ['url', 'categorie', 'titre', 'date', 'auteur', 'contenu', 'image_url']
        df_nouveaux = df_nouveaux[colonnes_ordre]
        
        # Ajouter au CSV existant
        df_nouveaux.to_csv(FICHIER_VEILLE, mode='a', header=False, index=False, encoding='utf-8-sig')
        
        print(f"\n💾 {len(nouveaux_articles)} nouveaux articles ajoutés à {FICHIER_VEILLE}")
        print(f"\n📊 Total dans {FICHIER_VEILLE}: {len(df_existant) + len(nouveaux_articles)} articles")
        
        # Afficher échantillon
        print(f"\n📰 Aperçu des nouveaux articles:")
        for i, article in enumerate(nouveaux_articles[:5], 1):
            print(f"  {i}. {article['titre'][:80]}... ({article['date']})")
        
        if len(nouveaux_articles) > 5:
            print(f"  ... et {len(nouveaux_articles) - 5} autres")
    
    print("\n" + "="*70)
    print("🎉 VEILLE TERMINÉE AVEC SUCCÈS!")
    print("="*70)

# ==============================================================================
# LANCEMENT
# ==============================================================================

if __name__ == "__main__":
    veille_automatique()
