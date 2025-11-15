#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Script de scraping SIMPLE pour L'Observateur Paalga
Approche alternative: exploration en profondeur depuis la page d'accueil
"""

import requests
from bs4 import BeautifulSoup
import json
import time
import random
import hashlib
import re
import logging
from datetime import datetime
from urllib.parse import urljoin
from pathlib import Path

# Configuration
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

BASE_URL = "https://www.lobservateur.bf"
OUTPUT_DIR = Path("data_observateur")
OUTPUT_DIR.mkdir(exist_ok=True)

USER_AGENTS = [
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0',
]


def get_page(url):
    """Récupère une page web."""
    try:
        headers = {'User-Agent': random.choice(USER_AGENTS)}
        response = requests.get(url, headers=headers, timeout=30)
        response.raise_for_status()
        time.sleep(random.uniform(1, 2))
        return response
    except Exception as e:
        logger.error(f"Erreur lors de la récupération de {url}: {e}")
        return None


def extract_article_links(soup):
    """Extrait tous les liens d'articles de la page."""
    links = []
    for a in soup.find_all('a', href=True):
        href = a['href']
        if 'option=com_k2' in href and 'view=item' in href and 'id=' in href:
            full_url = urljoin(BASE_URL, href)
            if full_url not in links:
                links.append(full_url)
    return links


def clean_text(text):
    """Nettoie le texte."""
    if not text:
        return ""
    text = re.sub(r'\s+', ' ', text)
    return text.strip()


def parse_date(date_str):
    """Parse une date."""
    if not date_str:
        return ""
    
    date_str = date_str.strip().upper()
    
    months = {
        'JANVIER': '01', 'FÉVRIER': '02', 'FEVRIER': '02', 'MARS': '03',
        'AVRIL': '04', 'MAI': '05', 'JUIN': '06', 'JUILLET': '07',
        'AOÛT': '08', 'AOUT': '08', 'SEPTEMBRE': '09', 'OCTOBRE': '10',
        'NOVEMBRE': '11', 'DÉCEMBRE': '12', 'DECEMBRE': '12'
    }
    
    # Format: "NOVEMBRE 13, 2025"
    match = re.search(r'(\w+)\s+(\d{1,2}),?\s+(\d{4})', date_str)
    if match:
        month_name, day, year = match.groups()
        if month_name in months:
            return f"{year}-{months[month_name]}-{day.zfill(2)}"
    
    # Format: "18-05-2025"
    match = re.search(r'(\d{1,2})[-/](\d{1,2})[-/](\d{4})', date_str)
    if match:
        day, month, year = match.groups()
        return f"{year}-{month.zfill(2)}-{day.zfill(2)}"
    
    return ""


def scrape_article(url):
    """Scrape un article."""
    logger.info(f"Scraping: {url}")
    
    response = get_page(url)
    if not response:
        return None
    
    soup = BeautifulSoup(response.content, 'html.parser')
    
    article = {}
    
    # Titre
    title_tag = soup.find('h1', class_='itemTitle') or soup.find('h1')
    article['titre'] = clean_text(title_tag.get_text()) if title_tag else ""
    
    # Date
    date_tag = soup.find('span', class_='itemDateCreated') or soup.find('time')
    raw_date = clean_text(date_tag.get_text()) if date_tag else ""
    article['date'] = parse_date(raw_date)
    
    # Auteur
    author_tag = soup.find('span', class_='itemAuthor')
    article['auteur'] = clean_text(author_tag.get_text()) if author_tag else None
    
    # Contenu
    content_tag = soup.find('div', class_='itemFullText')
    if content_tag:
        # Supprimer scripts et styles
        for tag in content_tag(['script', 'style', 'iframe']):
            tag.decompose()
        article['contenu_nettoye'] = clean_text(content_tag.get_text())
    else:
        article['contenu_nettoye'] = ""
    
    # Image
    img_tag = soup.find('img', class_='itemImage')
    if img_tag:
        article['image_url'] = urljoin(BASE_URL, img_tag.get('src', ''))
    else:
        article['image_url'] = None
    
    # Tags
    tags = []
    tags_container = soup.find('div', class_='itemTagsBlock')
    if tags_container:
        for tag in tags_container.find_all('a'):
            tag_text = clean_text(tag.get_text())
            if tag_text:
                tags.append(tag_text)
    article['tags'] = tags
    
    article['url'] = url
    article['media'] = "L'Observateur Paalga"
    article['scraped_at'] = datetime.now().isoformat()
    
    # ID unique
    article['id'] = hashlib.sha1(f"{article['titre']}_{article['date']}".encode()).hexdigest()
    
    # Catégoriser
    article['categorie'] = categorize(article)
    
    return article


def categorize(article):
    """Détermine la catégorie d'un article."""
    titre = article.get('titre', '').lower()
    contenu = article.get('contenu_nettoye', '').lower()[:300]
    text = f"{titre} {contenu}"
    
    if any(word in text for word in ['politique', 'gouvernement', 'ministre', 'président']):
        return "POLITIQUE"
    elif any(word in text for word in ['sport', 'football', 'match', 'équipe']):
        return "SPORTS"
    elif any(word in text for word in ['société', 'social', 'éducation', 'santé']):
        return "SOCIÉTÉ"
    elif any(word in text for word in ['édito', 'editorial', 'opinion']):
        return "EDITO"
    else:
        return "DIVERS"


def main():
    """Point d'entrée principal."""
    logger.info("=" * 80)
    logger.info("DÉMARRAGE DU SCRAPING SIMPLE")
    logger.info("=" * 80)
    
    all_articles = []
    visited_urls = set()
    
    # Étape 1: Explorer la page d'accueil
    logger.info("Exploration de la page d'accueil...")
    response = get_page(BASE_URL)
    
    if not response:
        logger.error("Impossible de récupérer la page d'accueil")
        return
    
    soup = BeautifulSoup(response.content, 'html.parser')
    article_links = extract_article_links(soup)
    
    logger.info(f"Trouvé {len(article_links)} articles sur la page d'accueil")
    
    # Étape 2: Scraper chaque article
    for idx, url in enumerate(article_links, 1):
        if url in visited_urls:
            continue
        
        visited_urls.add(url)
        
        article = scrape_article(url)
        if article and article.get('titre'):
            all_articles.append(article)
            logger.info(f"[{idx}/{len(article_links)}] ✓ {article['categorie']}: {article['titre'][:50]}...")
    
    # Étape 3: Exporter les données
    if all_articles:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        # JSON
        json_file = OUTPUT_DIR / f"observateur_simple_{timestamp}.json"
        with open(json_file, 'w', encoding='utf-8') as f:
            json.dump({
                "metadata": {
                    "source": "L'Observateur Paalga",
                    "total_articles": len(all_articles),
                    "scraped_at": datetime.now().isoformat()
                },
                "articles": all_articles
            }, f, ensure_ascii=False, indent=2)
        
        logger.info(f"Données exportées: {json_file}")
        
        # Statistiques
        stats = {}
        for article in all_articles:
            cat = article['categorie']
            stats[cat] = stats.get(cat, 0) + 1
        
        logger.info("=" * 80)
        logger.info(f"TOTAL: {len(all_articles)} articles")
        logger.info("RÉPARTITION:")
        for cat, count in sorted(stats.items()):
            logger.info(f"  {cat}: {count}")
        logger.info("=" * 80)
        
        print(json.dumps({"total_articles": len(all_articles), "by_category": stats}, 
                        ensure_ascii=False, indent=2))
    
    else:
        logger.warning("Aucun article collecté!")


if __name__ == "__main__":
    main()
