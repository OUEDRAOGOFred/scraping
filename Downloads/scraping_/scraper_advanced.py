#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Script de scraping AVANCÉ pour L'Observateur Paalga
Explore en profondeur pour obtenir 300+ articles
"""

import requests
from bs4 import BeautifulSoup
import json
import csv
import time
import random
import hashlib
import re
import logging
from datetime import datetime
from urllib.parse import urljoin, urlparse, parse_qs
from pathlib import Path
from collections import defaultdict

# Configuration
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('scraper_advanced.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

BASE_URL = "https://www.lobservateur.bf"
OUTPUT_DIR = Path("data_observateur")
OUTPUT_DIR.mkdir(exist_ok=True)

USER_AGENTS = [
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0',
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36',
]

TARGET_ARTICLES = 300  # Objectif: 300+ articles


def get_page(url, retries=3):
    """Récupère une page avec retry."""
    for attempt in range(retries):
        try:
            headers = {'User-Agent': random.choice(USER_AGENTS)}
            response = requests.get(url, headers=headers, timeout=30)
            response.raise_for_status()
            time.sleep(random.uniform(0.5, 1.5))
            return response
        except Exception as e:
            if attempt < retries - 1:
                wait = 2 ** attempt
                logger.warning(f"Erreur ({e}), retry dans {wait}s...")
                time.sleep(wait)
            else:
                logger.error(f"Échec définitif pour {url}")
                return None


def extract_all_links(soup):
    """Extrait TOUS les liens K2 (articles ET listes)."""
    links = {'articles': set(), 'lists': set()}
    
    for a in soup.find_all('a', href=True):
        href = a['href']
        full_url = urljoin(BASE_URL, href)
        
        if 'option=com_k2' in href:
            if 'view=item' in href and '&id=' in href:
                # Lien d'article
                links['articles'].add(full_url)
            elif 'view=itemlist' in href or 'task=category' in href:
                # Lien de liste/catégorie
                links['lists'].add(full_url)
    
    return links


def find_pagination_links(soup):
    """Trouve les liens de pagination."""
    pagination_links = set()
    
    # Chercher pagination
    pagination = soup.find('div', class_='pagination') or soup.find('ul', class_='pagination')
    if pagination:
        for a in pagination.find_all('a', href=True):
            href = a['href']
            if 'limitstart=' in href or 'page=' in href:
                pagination_links.add(urljoin(BASE_URL, href))
    
    # Chercher aussi les liens avec limitstart dans toute la page
    for a in soup.find_all('a', href=True):
        href = a['href']
        if 'option=com_k2' in href and 'limitstart=' in href:
            pagination_links.add(urljoin(BASE_URL, href))
    
    return pagination_links


def explore_deeply():
    """Explore le site en profondeur pour trouver tous les articles."""
    logger.info("=" * 80)
    logger.info("EXPLORATION PROFONDE DU SITE")
    logger.info("=" * 80)
    
    all_article_urls = set()
    all_list_urls = set()
    visited_pages = set()
    
    # Commencer par la page d'accueil
    to_visit = [BASE_URL]
    
    iteration = 0
    max_iterations = 50  # Limiter pour éviter boucle infinie
    
    while to_visit and iteration < max_iterations and len(all_article_urls) < TARGET_ARTICLES * 2:
        iteration += 1
        current_url = to_visit.pop(0)
        
        if current_url in visited_pages:
            continue
        
        visited_pages.add(current_url)
        logger.info(f"[{iteration}] Exploration: {current_url[:80]}...")
        
        response = get_page(current_url)
        if not response:
            continue
        
        soup = BeautifulSoup(response.content, 'html.parser')
        
        # Extraire tous les liens
        links = extract_all_links(soup)
        new_articles = links['articles'] - all_article_urls
        new_lists = links['lists'] - all_list_urls
        
        all_article_urls.update(new_articles)
        all_list_urls.update(new_lists)
        
        logger.info(f"  → +{len(new_articles)} articles, +{len(new_lists)} listes | Total articles: {len(all_article_urls)}")
        
        # Ajouter les nouvelles listes à visiter
        for list_url in list(new_lists)[:5]:  # Limiter à 5 par page
            if list_url not in visited_pages:
                to_visit.append(list_url)
        
        # Chercher pagination
        pagination_links = find_pagination_links(soup)
        for pag_url in pagination_links:
            if pag_url not in visited_pages:
                to_visit.append(pag_url)
        
        if len(all_article_urls) >= TARGET_ARTICLES:
            logger.info(f"✓ Objectif atteint: {len(all_article_urls)} articles trouvés")
            break
    
    logger.info(f"Exploration terminée: {len(all_article_urls)} articles découverts")
    return list(all_article_urls)


def clean_text(text):
    """Nettoie le texte."""
    if not text:
        return ""
    text = re.sub(r'\s+', ' ', text)
    text = text.replace('\u2019', "'").replace('\u201c', '"').replace('\u201d', '"')
    return text.strip()


def parse_date(date_str):
    """Parse une date - version améliorée."""
    if not date_str:
        return ""
    
    date_str = date_str.strip().upper()
    # Nettoyer les caractères spéciaux
    date_str = date_str.replace('\u202f', ' ').replace('\xa0', ' ')
    
    months = {
        'JANVIER': '01', 'JAN': '01', 'FÉVRIER': '02', 'FEVRIER': '02', 'FÉV': '02', 'FEV': '02',
        'MARS': '03', 'MAR': '03', 'AVRIL': '04', 'AVR': '04', 'MAI': '05',
        'JUIN': '06', 'JUN': '06', 'JUILLET': '07', 'JUIL': '07', 'JUL': '07',
        'AOÛT': '08', 'AOUT': '08', 'AOU': '08', 'AOÛ': '08',
        'SEPTEMBRE': '09', 'SEP': '09', 'SEPT': '09',
        'OCTOBRE': '10', 'OCT': '10', 'NOVEMBRE': '11', 'NOV': '11',
        'DÉCEMBRE': '12', 'DECEMBRE': '12', 'DEC': '12', 'DÉC': '12'
    }
    
    try:
        # Format: "NOVEMBRE 13, 2025" ou "13 NOVEMBRE 2025"
        match = re.search(r'(\w+)\s+(\d{1,2})[,\s]+(\d{4})', date_str)
        if match:
            word1, day, year = match.groups()
            if word1 in months:
                return f"{year}-{months[word1]}-{day.zfill(2)}"
        
        # Format inverse: "13 NOVEMBRE 2025"
        match = re.search(r'(\d{1,2})\s+(\w+)[,\s]+(\d{4})', date_str)
        if match:
            day, month_name, year = match.groups()
            if month_name in months:
                return f"{year}-{months[month_name]}-{day.zfill(2)}"
        
        # Format: "18-05-2025" ou "18/05/2025"
        match = re.search(r'(\d{1,2})[-/](\d{1,2})[-/](\d{4})', date_str)
        if match:
            day, month, year = match.groups()
            return f"{year}-{month.zfill(2)}-{day.zfill(2)}"
        
        # Format: "2025-05-18"
        match = re.search(r'(\d{4})[-/](\d{1,2})[-/](\d{1,2})', date_str)
        if match:
            year, month, day = match.groups()
            return f"{year}-{month.zfill(2)}-{day.zfill(2)}"
        
        # Chercher juste année-mois-jour dans le texte
        match = re.search(r'(\d{4})-(\d{2})-(\d{2})', date_str)
        if match:
            return match.group(0)
            
    except Exception as e:
        logger.debug(f"Erreur parsing date '{date_str}': {e}")
    
    return ""


def categorize(article):
    """Détermine la catégorie."""
    titre = article.get('titre', '').lower()
    contenu = article.get('contenu_nettoye', '').lower()[:500]
    text = f"{titre} {contenu}"
    
    keywords = {
        'POLITIQUE': ['politique', 'gouvernement', 'ministre', 'président', 'parlement', 'élection', 'diplomatie', 'parti'],
        'SOCIÉTÉ': ['société', 'social', 'éducation', 'santé', 'culture', 'tradition', 'femme', 'enfant', 'famille'],
        'SPORTS': ['sport', 'football', 'match', 'équipe', 'joueur', 'coupe', 'championnat', 'stade', 'can'],
        'ÉCONOMIE': ['économie', 'entreprise', 'commerce', 'finances', 'budget', 'investissement', 'banque'],
        'EDITO': ['édito', 'editorial', 'opinion', 'analyse', 'chronique'],
    }
    
    scores = {}
    for cat, words in keywords.items():
        score = sum(1 for word in words if word in text)
        scores[cat] = score
    
    if scores:
        best = max(scores, key=scores.get)
        if scores[best] > 0:
            return best
    
    return "DIVERS"


def scrape_article(url):
    """Scrape un article."""
    response = get_page(url)
    if not response:
        return None
    
    soup = BeautifulSoup(response.content, 'html.parser')
    
    article = {}
    
    # Titre
    title_tag = soup.find('h1', class_='itemTitle') or soup.find('h1')
    article['titre'] = clean_text(title_tag.get_text()) if title_tag else ""
    
    if not article['titre']:
        return None
    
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
        for tag in content_tag(['script', 'style', 'iframe', 'aside']):
            tag.decompose()
        article['contenu_brut'] = str(content_tag)
        article['contenu_nettoye'] = clean_text(content_tag.get_text())
    else:
        article['contenu_brut'] = ""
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
    
    # Commentaires
    article['commentaires_count'] = None
    article['engagement'] = {
        'likes': None,
        'partages': None,
        'commentaires': None
    }
    
    article['url'] = url
    article['media'] = "L'Observateur Paalga"
    article['scraped_at'] = datetime.now().isoformat()
    article['id'] = hashlib.sha1(f"{article['titre']}_{article['date']}".encode('utf-8')).hexdigest()
    article['categorie'] = categorize(article)
    
    return article


def main():
    """Point d'entrée principal."""
    start_time = time.time()
    
    logger.info("=" * 80)
    logger.info("SCRAPER AVANCÉ L'OBSERVATEUR PAALGA")
    logger.info("=" * 80)
    
    # Phase 1: Exploration
    article_urls = explore_deeply()
    
    logger.info(f"\nPhase 1 terminée: {len(article_urls)} URLs découvertes\n")
    
    # Phase 2: Scraping
    logger.info("=" * 80)
    logger.info(f"PHASE 2: SCRAPING DE {len(article_urls)} ARTICLES")
    logger.info("=" * 80)
    
    all_articles = []
    failed = 0
    
    for idx, url in enumerate(article_urls, 1):
        logger.info(f"[{idx}/{len(article_urls)}] Scraping...")
        
        article = scrape_article(url)
        
        if article:
            all_articles.append(article)
            logger.info(f"  ✓ {article['categorie']}: {article['titre'][:60]}...")
        else:
            failed += 1
            logger.warning(f"  ✗ Échec")
        
        # Pause tous les 20 articles
        if idx % 20 == 0:
            logger.info(f"Pause de 3s... ({idx}/{len(article_urls)})")
            time.sleep(3)
    
    # Phase 3: Export
    logger.info("=" * 80)
    logger.info("PHASE 3: EXPORT DES DONNÉES")
    logger.info("=" * 80)
    
    if all_articles:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        # JSON complet
        json_file = OUTPUT_DIR / f"observateur_complet_{timestamp}.json"
        with open(json_file, 'w', encoding='utf-8') as f:
            json.dump({
                "metadata": {
                    "source": "L'Observateur Paalga",
                    "url": BASE_URL,
                    "total_articles": len(all_articles),
                    "failed": failed,
                    "scraped_at": datetime.now().isoformat(),
                    "duration_seconds": int(time.time() - start_time)
                },
                "articles": all_articles
            }, f, ensure_ascii=False, indent=2)
        
        logger.info(f"✓ JSON: {json_file}")
        
        # CSV
        csv_file = OUTPUT_DIR / "articles_clean.csv"
        with open(csv_file, 'w', newline='', encoding='utf-8') as f:
            fieldnames = ['id', 'media', 'categorie', 'titre', 'url', 'date', 'auteur', 
                         'image_url', 'tags', 'contenu_nettoye', 'commentaires_count', 'scraped_at']
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            
            for article in all_articles:
                row = {
                    'id': article.get('id', ''),
                    'media': article.get('media', ''),
                    'categorie': article.get('categorie', ''),
                    'titre': article.get('titre', ''),
                    'url': article.get('url', ''),
                    'date': article.get('date', ''),
                    'auteur': article.get('auteur', ''),
                    'image_url': article.get('image_url', ''),
                    'tags': ', '.join(article.get('tags', [])),
                    'contenu_nettoye': article.get('contenu_nettoye', ''),
                    'commentaires_count': article.get('commentaires_count', ''),
                    'scraped_at': article.get('scraped_at', '')
                }
                writer.writerow(row)
        
        logger.info(f"✓ CSV: {csv_file}")
        
        # Statistiques
        stats = defaultdict(int)
        for article in all_articles:
            stats[article['categorie']] += 1
        
        elapsed = time.time() - start_time
        
        logger.info("=" * 80)
        logger.info("RÉSUMÉ FINAL")
        logger.info("=" * 80)
        logger.info(f"Durée: {elapsed:.0f}s ({elapsed/60:.1f} min)")
        logger.info(f"Total articles: {len(all_articles)}")
        logger.info(f"Échecs: {failed}")
        logger.info("\nRépartition par catégorie:")
        for cat in sorted(stats.keys()):
            logger.info(f"  {cat}: {stats[cat]}")
        logger.info("=" * 80)
        
        # Affichage JSON final
        summary = {
            "total_articles": len(all_articles),
            "by_category": dict(stats)
        }
        print("\n" + json.dumps(summary, ensure_ascii=False, indent=2))
    
    else:
        logger.error("Aucun article collecté!")


if __name__ == "__main__":
    main()
