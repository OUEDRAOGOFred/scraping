#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Script FINAL de scraping pour L'Observateur Paalga
Scrape TOUTES les catégories + sous-catégories avec pagination
Objectif: 50+ articles par catégorie/sous-catégorie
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

# Configuration logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('scraper_final.log', encoding='utf-8'),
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
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
]

# Configuration des catégories découvertes automatiquement
CATEGORIES = {
    "POLITIQUE": {
        "main": "id=43&Itemid=102",
        "subcategories": {}  # Les sous-catégories seront dans la même page
    },
    "SOCIÉTÉ": {
        "main": "id=23&Itemid=112",
        "subcategories": {}
    },
    "SPORTS": {
        "main": "id=25&Itemid=149",
        "subcategories": {}
    },
    "ARTS & CULTURE": {
        "main": "id=37&Itemid=303",
        "subcategories": {}
    },
    "EDITORIAL": {
        "main": "id=36&Itemid=148",
        "subcategories": {}
    }
}

TARGET_PER_CATEGORY = 50  # Objectif par catégorie
MAX_PAGES_PER_CATEGORY = 10  # Maximum de pages à explorer par catégorie


def get_page(url, retries=3):
    """Récupère une page avec retry."""
    for attempt in range(retries):
        try:
            headers = {
                'User-Agent': random.choice(USER_AGENTS),
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
                'Accept-Language': 'fr-FR,fr;q=0.9,en;q=0.8',
            }
            response = requests.get(url, headers=headers, timeout=30)
            response.raise_for_status()
            time.sleep(random.uniform(1, 2))
            return response
        except Exception as e:
            if attempt < retries - 1:
                wait = 2 ** attempt
                logger.warning(f"Tentative {attempt+1}/{retries} échouée: {e}, retry dans {wait}s...")
                time.sleep(wait)
            else:
                logger.error(f"Échec définitif pour {url}: {e}")
                return None


def extract_article_links(soup):
    """Extrait les liens d'articles d'une page."""
    links = []
    for a in soup.find_all('a', href=True):
        href = a['href']
        # Filtrer uniquement les articles (view=item)
        if 'option=com_k2' in href and 'view=item' in href and '&id=' in href:
            # Exclure les liens vers des catégories
            if 'itemlist' not in href.lower() and 'category' not in href.lower():
                full_url = urljoin(BASE_URL, href)
                if full_url not in links:
                    links.append(full_url)
    return links


def get_next_page_url(soup, current_url):
    """Trouve l'URL de la page suivante."""
    # Chercher le bouton "Suivant" dans la pagination
    pagination = soup.find('div', class_='pagination') or soup.find('ul', class_='pagination')
    
    if pagination:
        # Chercher lien "next" ou "›" ou "»"
        for a in pagination.find_all('a', href=True):
            text = a.get_text().strip()
            if text in ['›', '»', 'Suivant', 'Next', 'next']:
                return urljoin(BASE_URL, a['href'])
        
        # Chercher par classe "next"
        next_link = pagination.find('a', class_=re.compile(r'next', re.I))
        if next_link and next_link.get('href'):
            return urljoin(BASE_URL, next_link['href'])
    
    # Méthode alternative: chercher limitstart dans les liens
    parsed = urlparse(current_url)
    query = parse_qs(parsed.query)
    current_start = int(query.get('limitstart', [0])[0])
    
    # Essayer limitstart + 10, 15, 20
    for increment in [10, 15, 20]:
        next_start = current_start + increment
        test_url = re.sub(r'limitstart=\d+', f'limitstart={next_start}', current_url)
        if test_url != current_url:
            return test_url
        elif 'limitstart=' not in current_url:
            separator = '&' if '?' in current_url else '?'
            return f"{current_url}{separator}limitstart={increment}"
    
    return None


def clean_text(text):
    """Nettoie le texte."""
    if not text:
        return ""
    text = re.sub(r'\s+', ' ', text)
    text = text.replace('\u2019', "'").replace('\u201c', '"').replace('\u201d', '"')
    text = text.replace('\u202f', ' ').replace('\xa0', ' ')
    return text.strip()


def parse_date(date_str):
    """Parse une date - version ultra-complète."""
    if not date_str:
        return ""
    
    date_str = clean_text(date_str).upper()
    
    months = {
        'JANVIER': '01', 'JAN': '01', 'FÉVRIER': '02', 'FEVRIER': '02', 'FÉV': '02', 'FEV': '02',
        'MARS': '03', 'MAR': '03', 'AVRIL': '04', 'AVR': '04', 'AVL': '04', 'MAI': '05',
        'JUIN': '06', 'JUN': '06', 'JUILLET': '07', 'JUIL': '07', 'JUL': '07',
        'AOÛT': '08', 'AOUT': '08', 'AOU': '08', 'AOÛ': '08', 'AO': '08',
        'SEPTEMBRE': '09', 'SEP': '09', 'SEPT': '09',
        'OCTOBRE': '10', 'OCT': '10', 'NOVEMBRE': '11', 'NOV': '11',
        'DÉCEMBRE': '12', 'DECEMBRE': '12', 'DEC': '12', 'DÉC': '12'
    }
    
    try:
        # Format: "NOVEMBRE 13, 2025" ou "13 NOVEMBRE 2025"
        for pattern in [
            r'(\w+)\s+(\d{1,2})[,\s]+(\d{4})',  # NOVEMBRE 13, 2025
            r'(\d{1,2})\s+(\w+)[,\s]+(\d{4})',  # 13 NOVEMBRE 2025
            r'(\d{1,2})[-/](\d{1,2})[-/](\d{4})',  # 18-05-2025
            r'(\d{4})[-/](\d{1,2})[-/](\d{1,2})',  # 2025-05-18
        ]:
            match = re.search(pattern, date_str)
            if match:
                groups = match.groups()
                
                # Déterminer le format
                if groups[0] in months:  # MOIS jour année
                    return f"{groups[2]}-{months[groups[0]]}-{groups[1].zfill(2)}"
                elif len(groups) == 3 and groups[1] in months:  # jour MOIS année
                    return f"{groups[2]}-{months[groups[1]]}-{groups[0].zfill(2)}"
                elif groups[0].isdigit() and len(groups[0]) <= 2:  # DD-MM-YYYY
                    return f"{groups[2]}-{groups[1].zfill(2)}-{groups[0].zfill(2)}"
                elif groups[0].isdigit() and len(groups[0]) == 4:  # YYYY-MM-DD
                    return f"{groups[0]}-{groups[1].zfill(2)}-{groups[2].zfill(2)}"
        
    except Exception as e:
        logger.debug(f"Erreur parsing date '{date_str}': {e}")
    
    return ""


def scrape_article(url):
    """Scrape un article complet."""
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
    
    # Date - chercher dans plusieurs endroits
    date_tag = (
        soup.find('span', class_='itemDateCreated') or 
        soup.find('time') or
        soup.find('span', class_=re.compile(r'date', re.I)) or
        soup.find('dd', class_='create')
    )
    
    raw_date = ""
    if date_tag:
        raw_date = clean_text(date_tag.get_text())
        # Si c'est un tag time, essayer l'attribut datetime
        if date_tag.name == 'time' and date_tag.get('datetime'):
            raw_date = date_tag.get('datetime')
    
    article['date_raw'] = raw_date
    article['date'] = parse_date(raw_date)
    
    # Auteur
    author_tag = (
        soup.find('span', class_='itemAuthor') or
        soup.find('a', class_=re.compile(r'author', re.I)) or
        soup.find('dd', class_='createdby')
    )
    article['auteur'] = clean_text(author_tag.get_text()) if author_tag else None
    
    # Contenu
    content_tag = (
        soup.find('div', class_='itemFullText') or
        soup.find('div', class_='itemIntroText') or
        soup.find('div', class_=re.compile(r'(item.*text|article.*body|content)', re.I))
    )
    
    if content_tag:
        # Supprimer éléments indésirables
        for tag in content_tag(['script', 'style', 'iframe', 'aside', 'nav']):
            tag.decompose()
        
        article['contenu_brut'] = str(content_tag)
        article['contenu_nettoye'] = clean_text(content_tag.get_text())
    else:
        article['contenu_brut'] = ""
        article['contenu_nettoye'] = ""
    
    # Image principale
    img_tag = (
        soup.find('img', class_='itemImage') or
        soup.find('div', class_='itemImageBlock')
    )
    
    if img_tag:
        if img_tag.name == 'img':
            img_url = img_tag.get('src', '')
        else:
            img = img_tag.find('img')
            img_url = img.get('src', '') if img else ''
        article['image_url'] = urljoin(BASE_URL, img_url) if img_url else None
    else:
        article['image_url'] = None
    
    # Tags
    tags = []
    tags_container = soup.find('div', class_='itemTagsBlock') or soup.find('ul', class_='itemTags')
    if tags_container:
        for tag in tags_container.find_all('a'):
            tag_text = clean_text(tag.get_text())
            if tag_text:
                tags.append(tag_text)
    article['tags'] = tags
    
    # Commentaires
    comments_count = None
    comments_tag = soup.find(string=re.compile(r'(\d+)\s*(commentaire|comment)', re.I))
    if comments_tag:
        match = re.search(r'(\d+)', comments_tag)
        if match:
            comments_count = int(match.group(1))
    
    article['commentaires_count'] = comments_count
    article['engagement'] = {
        'likes': None,
        'partages': None,
        'commentaires': comments_count
    }
    
    article['url'] = url
    article['media'] = "L'Observateur Paalga"
    article['scraped_at'] = datetime.now().isoformat()
    article['id'] = hashlib.sha1(f"{article['titre']}_{article['date']}".encode('utf-8')).hexdigest()
    
    return article


def scrape_category_with_pagination(category_name, itemid, target=TARGET_PER_CATEGORY):
    """
    Scrape une catégorie avec pagination.
    
    Args:
        category_name: Nom de la catégorie
        itemid: Itemid de la catégorie (ex: "Itemid=103")
        target: Nombre cible d'articles
    
    Returns:
        Liste des articles
    """
    logger.info(f"\n{'='*80}")
    logger.info(f"SCRAPING: {category_name}")
    logger.info(f"{'='*80}")
    
    # Construire l'URL de base de la catégorie
    base_url = f"{BASE_URL}/index.php?option=com_k2&view=itemlist&layout=category&task=category&{itemid}"
    
    articles = []
    visited_urls = set()
    current_url = base_url
    page_num = 1
    
    while len(articles) < target and page_num <= MAX_PAGES_PER_CATEGORY:
        logger.info(f"Page {page_num}: {current_url}")
        
        response = get_page(current_url)
        if not response:
            logger.warning(f"Impossible de récupérer la page {page_num}")
            break
        
        soup = BeautifulSoup(response.content, 'html.parser')
        
        # Extraire les liens d'articles
        article_links = extract_article_links(soup)
        logger.info(f"  → Trouvé {len(article_links)} liens d'articles")
        
        if not article_links:
            logger.warning("Aucun article trouvé sur cette page")
            break
        
        # Scraper chaque article
        new_articles = 0
        for url in article_links:
            if url in visited_urls:
                continue
            
            if len(articles) >= target:
                break
            
            visited_urls.add(url)
            
            try:
                article_data = scrape_article(url)
                
                if article_data and article_data.get('titre'):
                    article_data['categorie'] = category_name
                    articles.append(article_data)
                    new_articles += 1
                    logger.info(f"  [{len(articles)}/{target}] ✓ {article_data['titre'][:60]}... (Date: {article_data['date']})")
                    
                    # Sauvegarde progressive tous les 10 articles
                    if len(articles) % 10 == 0:
                        save_progress(articles, category_name)
                else:
                    logger.warning(f"  ✗ Échec scraping")
            except KeyboardInterrupt:
                logger.warning("Interruption détectée, sauvegarde en cours...")
                save_progress(articles, category_name)
                raise
            except Exception as e:
                logger.error(f"Erreur lors du scraping de {url}: {e}")
                continue
        
        logger.info(f"  Total page {page_num}: +{new_articles} articles | Total catégorie: {len(articles)}")
        
        # Chercher page suivante
        if len(articles) < target:
            next_url = get_next_page_url(soup, current_url)
            if next_url and next_url != current_url:
                current_url = next_url
                page_num += 1
                time.sleep(2)  # Pause entre pages
            else:
                logger.info("Pas de page suivante trouvée")
                break
        else:
            logger.info(f"✓ Objectif atteint: {len(articles)} articles")
            break
    
    logger.info(f"{'='*80}")
    logger.info(f"FIN {category_name}: {len(articles)} articles collectés")
    logger.info(f"{'='*80}\n")
    
    # Sauvegarde finale de la catégorie
    save_progress(articles, category_name)
    
    return articles


def save_progress(articles, category_name="progress"):
    """Sauvegarde progressive des articles."""
    if not articles:
        return
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    safe_name = category_name.replace(" ", "_").replace("-", "_").replace("/", "_")
    
    progress_file = OUTPUT_DIR / f"progress_{safe_name}_{timestamp}.json"
    
    with open(progress_file, 'w', encoding='utf-8') as f:
        json.dump({
            "category": category_name,
            "count": len(articles),
            "saved_at": datetime.now().isoformat(),
            "articles": articles
        }, f, ensure_ascii=False, indent=2)
    
    logger.info(f"  💾 Sauvegarde progressive: {progress_file} ({len(articles)} articles)")



def main():
    """Point d'entrée principal."""
    start_time = time.time()
    
    logger.info("="*80)
    logger.info("SCRAPER FINAL - L'OBSERVATEUR PAALGA")
    logger.info("Catégories + Sous-catégories + Pagination")
    logger.info("="*80)
    
    all_articles = []
    stats = {}
    
    try:
        # Scraper toutes les catégories et sous-catégories
        for category_name, category_info in CATEGORIES.items():
            
            # Scraper la catégorie principale (si elle existe)
            if category_info['main']:
                cat_articles = scrape_category_with_pagination(
                    category_name, 
                    category_info['main']
                )
                all_articles.extend(cat_articles)
                stats[category_name] = len(cat_articles)
            
            # Scraper les sous-catégories
            for subcat_name, subcat_itemid in category_info['subcategories'].items():
                full_name = f"{category_name} - {subcat_name}"
                subcat_articles = scrape_category_with_pagination(
                    full_name,
                    subcat_itemid
                )
                all_articles.extend(subcat_articles)
                stats[full_name] = len(subcat_articles)
    
    except KeyboardInterrupt:
        logger.warning("\n⚠️  INTERRUPTION UTILISATEUR - Sauvegarde des données collectées...")
    
    except Exception as e:
        logger.error(f"Erreur fatale: {e}", exc_info=True)
    
    # Export des données
    logger.info("="*80)
    logger.info("EXPORT DES DONNÉES")
    logger.info("="*80)
    
    if all_articles:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        # JSON complet
        json_file = OUTPUT_DIR / f"observateur_final_{timestamp}.json"
        with open(json_file, 'w', encoding='utf-8') as f:
            json.dump({
                "metadata": {
                    "source": "L'Observateur Paalga",
                    "url": BASE_URL,
                    "total_articles": len(all_articles),
                    "scraped_at": datetime.now().isoformat(),
                    "duration_seconds": int(time.time() - start_time)
                },
                "articles": all_articles
            }, f, ensure_ascii=False, indent=2)
        
        logger.info(f"✓ JSON: {json_file}")
        
        # CSV nettoyé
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
        
        # Parquet (optionnel)
        try:
            import pandas as pd
            parquet_file = OUTPUT_DIR / "articles_clean.parquet"
            df = pd.DataFrame([{
                'id': a.get('id', ''),
                'media': a.get('media', ''),
                'categorie': a.get('categorie', ''),
                'titre': a.get('titre', ''),
                'url': a.get('url', ''),
                'date': a.get('date', ''),
                'auteur': a.get('auteur', ''),
                'image_url': a.get('image_url', ''),
                'tags': ', '.join(a.get('tags', [])),
                'contenu_nettoye': a.get('contenu_nettoye', ''),
                'commentaires_count': a.get('commentaires_count', None),
                'scraped_at': a.get('scraped_at', '')
            } for a in all_articles])
            df.to_parquet(parquet_file, index=False)
            logger.info(f"✓ Parquet: {parquet_file}")
        except ImportError:
            logger.info("Pandas non installé, export Parquet ignoré")
        
        # Résumé final
        elapsed = time.time() - start_time
        
        logger.info("="*80)
        logger.info("RÉSUMÉ FINAL")
        logger.info("="*80)
        logger.info(f"Durée totale: {elapsed:.0f}s ({elapsed/60:.1f} min)")
        logger.info(f"Total articles: {len(all_articles)}")
        logger.info("\nRépartition par catégorie:")
        for cat in sorted(stats.keys()):
            logger.info(f"  {cat}: {stats[cat]} articles")
        logger.info("="*80)
        
        # JSON résumé pour affichage
        summary = {
            "total_articles": len(all_articles),
            "by_category": stats
        }
        print("\n" + json.dumps(summary, ensure_ascii=False, indent=2))
    
    else:
        logger.error("❌ Aucun article collecté!")


if __name__ == "__main__":
    main()
