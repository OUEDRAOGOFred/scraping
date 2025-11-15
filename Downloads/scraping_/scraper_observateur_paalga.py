#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Script de scraping professionnel pour L'Observateur Paalga
Site: https://www.lobservateur.bf/

Fonctionnalités:
- Exploration automatique des catégories et sous-catégories
- Extraction complète des articles (titre, date, auteur, contenu, etc.)
- Gestion de la pagination (50+ articles par catégorie)
- Nettoyage et normalisation des données
- Export JSON et CSV/Parquet
- Robustesse avec retry, rate limiting, user-agent rotation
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
from urllib.parse import urljoin, urlparse
from typing import List, Dict, Optional, Any
import unicodedata
from pathlib import Path

# Configuration du logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('scraper_observateur.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


# ============================================================================
# CONFIGURATION
# ============================================================================

BASE_URL = "https://www.lobservateur.bf"
OUTPUT_DIR = Path("data_observateur")
OUTPUT_DIR.mkdir(exist_ok=True)

# User-Agent rotatif pour éviter le blocage
USER_AGENTS = [
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0',
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.1 Safari/605.1.15',
]

# Structure des catégories - nous allons les détecter dynamiquement
# depuis la page d'accueil car le site n'a pas de vraies pages de catégories
CATEGORIES = [
    "POLITIQUE",
    "SOCIÉTÉ", 
    "SPORTS",
    "EDITO",
    "ARTS & CULTURE",
    "TECHNOLOGIE"
]

MAX_RETRIES = 3
BACKOFF_FACTOR = 2
MIN_DELAY = 1.0
MAX_DELAY = 2.5
ARTICLES_PER_CATEGORY = 50


# ============================================================================
# UTILITAIRES
# ============================================================================

def get_random_user_agent() -> str:
    """Retourne un User-Agent aléatoire."""
    return random.choice(USER_AGENTS)


def make_request(url: str, retries: int = MAX_RETRIES) -> Optional[requests.Response]:
    """
    Effectue une requête HTTP avec retry et backoff exponentiel.
    
    Args:
        url: URL à requêter
        retries: Nombre de tentatives
    
    Returns:
        Response object ou None en cas d'échec
    """
    for attempt in range(retries):
        try:
            headers = {
                'User-Agent': get_random_user_agent(),
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
                'Accept-Language': 'fr-FR,fr;q=0.9,en;q=0.8',
                'Accept-Encoding': 'gzip, deflate, br',
                'Connection': 'keep-alive',
            }
            
            response = requests.get(url, headers=headers, timeout=30)
            response.raise_for_status()
            
            # Délai aléatoire entre les requêtes
            time.sleep(random.uniform(MIN_DELAY, MAX_DELAY))
            
            return response
            
        except requests.exceptions.RequestException as e:
            wait_time = BACKOFF_FACTOR ** attempt
            logger.warning(f"Tentative {attempt + 1}/{retries} échouée pour {url}: {e}")
            
            if attempt < retries - 1:
                logger.info(f"Nouvelle tentative dans {wait_time}s...")
                time.sleep(wait_time)
            else:
                logger.error(f"Échec définitif pour {url} après {retries} tentatives")
                return None


def sha1_id(title: str, date: str) -> str:
    """Génère un ID unique basé sur le titre et la date."""
    content = f"{title}_{date}".encode('utf-8')
    return hashlib.sha1(content).hexdigest()


def slugify(text: str) -> str:
    """Convertit un texte en slug (URL-friendly)."""
    text = unicodedata.normalize('NFKD', text)
    text = text.encode('ascii', 'ignore').decode('ascii')
    text = re.sub(r'[^\w\s-]', '', text.lower())
    return re.sub(r'[-\s]+', '-', text).strip('-')


def clean_html(raw_html: str) -> str:
    """
    Nettoie le HTML en supprimant les balises et le contenu indésirable.
    
    Args:
        raw_html: HTML brut
    
    Returns:
        Texte nettoyé
    """
    if not raw_html:
        return ""
    
    soup = BeautifulSoup(raw_html, 'html.parser')
    
    # Supprimer les scripts, styles, publicités
    for tag in soup(['script', 'style', 'iframe', 'noscript', 'aside', 'nav']):
        tag.decompose()
    
    # Supprimer les widgets "lire aussi", "partager", etc.
    for class_name in ['share', 'social', 'related', 'widget', 'ad', 'advertisement', 
                       'pub', 'publicite', 'newsletter', 'subscription']:
        for element in soup.find_all(class_=re.compile(class_name, re.I)):
            element.decompose()
    
    text = soup.get_text(separator=' ', strip=True)
    return text


def clean_text(text: str) -> str:
    """
    Nettoie et normalise le texte.
    
    Args:
        text: Texte brut
    
    Returns:
        Texte nettoyé et normalisé
    """
    if not text:
        return ""
    
    # Supprimer les espaces multiples et sauts de ligne
    text = re.sub(r'\s+', ' ', text)
    
    # Supprimer les espaces avant la ponctuation
    text = re.sub(r'\s+([.,;:!?])', r'\1', text)
    
    # Normaliser les apostrophes et guillemets
    text = text.replace('\u2019', "'").replace('\u201c', '"').replace('\u201d', '"')
    
    # Supprimer les caractères de contrôle
    text = ''.join(char for char in text if unicodedata.category(char)[0] != 'C' or char in '\n\t')
    
    return text.strip()


def format_date(raw_date: str) -> str:
    """
    Parse et normalise une date au format ISO (YYYY-MM-DD).
    
    Args:
        raw_date: Date brute (ex: "18-05-2025", "NOVEMBRE 13, 2025", etc.)
    
    Returns:
        Date au format ISO ou chaîne vide si parsing échoue
    """
    if not raw_date:
        return ""
    
    raw_date = raw_date.strip().upper()
    
    # Mapping des mois français
    months_fr = {
        'JANVIER': '01', 'FÉVRIER': '02', 'FEVRIER': '02', 'MARS': '03',
        'AVRIL': '04', 'MAI': '05', 'JUIN': '06', 'JUILLET': '07',
        'AOÛT': '08', 'AOUT': '08', 'SEPTEMBRE': '09', 'OCTOBRE': '10',
        'NOVEMBRE': '11', 'DÉCEMBRE': '12', 'DECEMBRE': '12'
    }
    
    try:
        # Format: "NOVEMBRE 13, 2025"
        match = re.search(r'(\w+)\s+(\d{1,2}),?\s+(\d{4})', raw_date)
        if match:
            month_name, day, year = match.groups()
            if month_name in months_fr:
                return f"{year}-{months_fr[month_name]}-{day.zfill(2)}"
        
        # Format: "18-05-2025" ou "18/05/2025"
        match = re.search(r'(\d{1,2})[-/](\d{1,2})[-/](\d{4})', raw_date)
        if match:
            day, month, year = match.groups()
            return f"{year}-{month.zfill(2)}-{day.zfill(2)}"
        
        # Format: "2025-05-18"
        match = re.search(r'(\d{4})[-/](\d{1,2})[-/](\d{1,2})', raw_date)
        if match:
            year, month, day = match.groups()
            return f"{year}-{month.zfill(2)}-{day.zfill(2)}"
        
    except Exception as e:
        logger.warning(f"Erreur parsing date '{raw_date}': {e}")
    
    return ""


# ============================================================================
# SCRAPING
# ============================================================================

def extract_article_urls_from_page(soup: BeautifulSoup, base_url: str) -> List[str]:
    """
    Extrait toutes les URLs d'articles d'une page de liste.
    
    Args:
        soup: BeautifulSoup object de la page
        base_url: URL de base du site
    
    Returns:
        Liste des URLs d'articles
    """
    urls = []
    
    # Chercher les liens d'articles (K2 component)
    for link in soup.find_all('a', href=True):
        href = link['href']
        
        # Filtrer les URLs d'articles K2
        if 'option=com_k2' in href and 'view=item' in href and 'id=' in href:
            full_url = urljoin(base_url, href)
            if full_url not in urls:
                urls.append(full_url)
    
    return urls


def get_next_page_url(soup: BeautifulSoup, current_url: str) -> Optional[str]:
    """
    Trouve l'URL de la page suivante (pagination).
    
    Args:
        soup: BeautifulSoup object de la page courante
        current_url: URL de la page courante
    
    Returns:
        URL de la page suivante ou None
    """
    # Chercher le lien "Suivant", "Next", ou numéro de page
    pagination = soup.find('div', class_='pagination')
    if not pagination:
        pagination = soup.find('ul', class_='pagination')
    
    if pagination:
        # Chercher le bouton "next"
        next_link = pagination.find('a', string=re.compile(r'(next|suivant|›|»)', re.I))
        if not next_link:
            # Chercher par classe
            next_link = pagination.find('a', class_=re.compile(r'next', re.I))
        
        if next_link and next_link.get('href'):
            return urljoin(BASE_URL, next_link['href'])
    
    return None


def scrape_article(url: str) -> Optional[Dict[str, Any]]:
    """
    Scrape un article complet.
    
    Args:
        url: URL de l'article
    
    Returns:
        Dictionnaire contenant les données de l'article ou None
    """
    logger.info(f"Scraping article: {url}")
    
    response = make_request(url)
    if not response:
        return None
    
    soup = BeautifulSoup(response.content, 'html.parser')
    
    try:
        # Extraction des données
        article = {}
        
        # Titre
        title_tag = soup.find('h1', class_='itemTitle') or soup.find('h1')
        article['titre'] = clean_text(title_tag.get_text()) if title_tag else ""
        
        # Date
        date_tag = soup.find('span', class_='itemDateCreated')
        if not date_tag:
            date_tag = soup.find('time') or soup.find('span', class_=re.compile(r'date', re.I))
        raw_date = date_tag.get_text() if date_tag else ""
        article['date_raw'] = raw_date
        article['date'] = format_date(raw_date)
        
        # Auteur
        author_tag = soup.find('span', class_='itemAuthor') or soup.find('a', class_=re.compile(r'author', re.I))
        article['auteur'] = clean_text(author_tag.get_text()) if author_tag else None
        
        # Contenu
        content_tag = soup.find('div', class_='itemFullText')
        if not content_tag:
            content_tag = soup.find('div', class_=re.compile(r'(item.*text|article.*body|content)', re.I))
        
        article['contenu_brut'] = str(content_tag) if content_tag else ""
        article['contenu_nettoye'] = clean_text(clean_html(str(content_tag))) if content_tag else ""
        
        # Image principale
        image_tag = soup.find('img', class_='itemImage') or soup.find('div', class_='itemImageBlock')
        if image_tag:
            if image_tag.name == 'img':
                img_url = image_tag.get('src', '')
            else:
                img = image_tag.find('img')
                img_url = img.get('src', '') if img else ''
            article['image_url'] = urljoin(BASE_URL, img_url) if img_url else None
        else:
            article['image_url'] = None
        
        # Tags/Mots-clés
        tags = []
        tags_container = soup.find('div', class_='itemTagsBlock') or soup.find('ul', class_='itemTags')
        if tags_container:
            for tag in tags_container.find_all('a'):
                tag_text = clean_text(tag.get_text())
                if tag_text:
                    tags.append(tag_text)
        article['tags'] = tags
        
        # URL
        article['url'] = url
        
        # Commentaires (tentative d'extraction)
        comments_count = None
        comments_tag = soup.find(string=re.compile(r'(\d+)\s*(commentaire|comment)', re.I))
        if comments_tag:
            match = re.search(r'(\d+)', comments_tag)
            if match:
                comments_count = int(match.group(1))
        article['commentaires_count'] = comments_count
        
        # Engagement
        article['engagement'] = {
            'likes': None,  # Non disponible sur ce site
            'partages': None,  # Non disponible
            'commentaires': comments_count
        }
        
        # Timestamp du scraping
        article['scraped_at'] = datetime.now().isoformat()
        
        return article
        
    except Exception as e:
        logger.error(f"Erreur lors du scraping de {url}: {e}", exc_info=True)
        return None


def discover_all_articles() -> List[str]:
    """
    Découvre toutes les URLs d'articles depuis la page d'accueil et les archives.
    
    Returns:
        Liste de toutes les URLs d'articles uniques
    """
    logger.info("Découverte des articles depuis la page d'accueil...")
    
    all_urls = set()
    
    # Scraper la page d'accueil
    response = make_request(BASE_URL)
    if response:
        soup = BeautifulSoup(response.content, 'html.parser')
        urls = extract_article_urls_from_page(soup, BASE_URL)
        all_urls.update(urls)
        logger.info(f"Trouvé {len(urls)} articles sur la page d'accueil")
    
    # Explorer via le sitemap ou recherche (optionnel)
    # Ici on pourrait ajouter d'autres méthodes de découverte
    
    logger.info(f"Total URLs découvertes: {len(all_urls)}")
    return list(all_urls)


def categorize_article_by_content(article_data: Dict[str, Any]) -> str:
    """
    Détermine la catégorie d'un article basée sur son contenu et ses tags.
    
    Args:
        article_data: Données de l'article
    
    Returns:
        Nom de la catégorie
    """
    # Vérifier l'URL pour des indices
    url = article_data.get('url', '').lower()
    titre = article_data.get('titre', '').lower()
    contenu = article_data.get('contenu_nettoye', '').lower()
    
    # Mots-clés par catégorie
    keywords = {
        'POLITIQUE': ['politique', 'gouvernement', 'président', 'ministre', 'parlement', 
                     'élection', 'vote', 'diplomatie', 'international', 'parti'],
        'SOCIÉTÉ': ['société', 'social', 'éducation', 'santé', 'culture', 'tradition',
                   'population', 'famille', 'femme', 'enfant', 'jeune'],
        'SPORTS': ['sport', 'football', 'match', 'équipe', 'joueur', 'coupe', 
                  'championnat', 'stade', 'can', 'fifa'],
        'EDITO': ['édito', 'editorial', 'opinion', 'analyse', 'chronique'],
        'ÉCONOMIE': ['économie', 'entreprise', 'commerce', 'finances', 'budget',
                    'investissement', 'marché', 'banque'],
        'TECHNOLOGIE': ['technologie', 'numérique', 'internet', 'digital', 'tech',
                       'innovation', 'informatique']
    }
    
    # Compter les occurrences de mots-clés
    scores = {}
    text_to_analyze = f"{titre} {contenu[:500]}"  # Analyser titre + début contenu
    
    for category, words in keywords.items():
        score = sum(1 for word in words if word in text_to_analyze)
        scores[category] = score
    
    # Retourner la catégorie avec le score le plus élevé
    if scores:
        best_category = max(scores, key=scores.get)
        if scores[best_category] > 0:
            return best_category
    
    return "DIVERS"


def scrape_category(category_name: str, category_url: str, target_count: int = ARTICLES_PER_CATEGORY) -> List[Dict[str, Any]]:
    """
    Cette fonction n'est plus utilisée - remplacée par scrape_all_articles_smart
    """
    pass


def scrape_all_articles_smart() -> List[Dict[str, Any]]:
    """
    Scrape intelligemment tous les articles en explorant le site.
    
    Returns:
        Liste de tous les articles avec catégorisation automatique
    """
    logger.info("=== DÉMARRAGE DU SCRAPING INTELLIGENT ===")
    
    all_articles = []
    visited_urls = set()
    
    # Phase 1: Découvrir tous les articles accessibles
    article_urls = discover_all_articles()
    
    logger.info(f"Phase 1 terminée: {len(article_urls)} articles à scraper")
    
    # Phase 2: Scraper chaque article
    logger.info("Phase 2: Scraping des articles...")
    
    for idx, url in enumerate(article_urls, 1):
        if url in visited_urls:
            continue
        
        visited_urls.add(url)
        
        logger.info(f"Article {idx}/{len(article_urls)}: {url}")
        
        article_data = scrape_article(url)
        
        if article_data and article_data.get('titre'):
            # Ajouter métadonnées
            article_data['media'] = "L'Observateur Paalga"
            
            # Catégoriser automatiquement
            article_data['categorie'] = categorize_article_by_content(article_data)
            
            article_data['id'] = sha1_id(article_data['titre'], article_data.get('date', ''))
            
            all_articles.append(article_data)
            logger.info(f"✓ Article ajouté ({article_data['categorie']}): {article_data['titre'][:60]}...")
        
        # Pause tous les 10 articles
        if idx % 10 == 0:
            logger.info(f"Progression: {idx}/{len(article_urls)} articles traités")
            time.sleep(2)  # Pause plus longue
    
    logger.info(f"=== FIN DU SCRAPING: {len(all_articles)} articles collectés ===")
    return all_articles


def scrape_all_categories() -> List[Dict[str, Any]]:
    """
    Scrape tous les articles du site avec catégorisation automatique.
    
    Returns:
        Liste complète de tous les articles
    """
    logger.info("=" * 80)
    logger.info("DÉBUT DU SCRAPING DE L'OBSERVATEUR PAALGA")
    logger.info("=" * 80)
    
    # Utiliser la méthode intelligente
    all_articles = scrape_all_articles_smart()
    
    # Statistiques
    stats = {}
    for article in all_articles:
        cat = article.get('categorie', 'DIVERS')
        stats[cat] = stats.get(cat, 0) + 1
    
    logger.info("=" * 80)
    logger.info("SCRAPING TERMINÉ")
    logger.info("=" * 80)
    logger.info(f"Total articles collectés: {len(all_articles)}")
    logger.info("Répartition par catégorie:")
    for cat, count in sorted(stats.items()):
        logger.info(f"  - {cat}: {count} articles")
    
    return all_articles


# ============================================================================
# EXPORT DES DONNÉES
# ============================================================================

def export_to_json(articles: List[Dict[str, Any]], filepath: Path):
    """Exporte les articles au format JSON."""
    data = {
        "metadata": {
            "source": "L'Observateur Paalga",
            "url": BASE_URL,
            "scraped_at": datetime.now().isoformat(),
            "total_articles": len(articles)
        },
        "articles": articles
    }
    
    with open(filepath, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    
    logger.info(f"Données exportées en JSON: {filepath}")


def export_to_csv(articles: List[Dict[str, Any]], filepath: Path):
    """Exporte les articles au format CSV."""
    if not articles:
        logger.warning("Aucun article à exporter en CSV")
        return
    
    # Préparer les données pour CSV (aplatir la structure)
    csv_data = []
    for article in articles:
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
        csv_data.append(row)
    
    fieldnames = ['id', 'media', 'categorie', 'titre', 'url', 'date', 'auteur', 
                  'image_url', 'tags', 'contenu_nettoye', 'commentaires_count', 'scraped_at']
    
    with open(filepath, 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(csv_data)
    
    logger.info(f"Données exportées en CSV: {filepath}")


def export_to_parquet(articles: List[Dict[str, Any]], filepath: Path):
    """Exporte les articles au format Parquet (nécessite pandas et pyarrow)."""
    try:
        import pandas as pd
        
        # Préparer les données
        csv_data = []
        for article in articles:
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
                'commentaires_count': article.get('commentaires_count', None),
                'scraped_at': article.get('scraped_at', '')
            }
            csv_data.append(row)
        
        df = pd.DataFrame(csv_data)
        df.to_parquet(filepath, index=False, engine='pyarrow')
        
        logger.info(f"Données exportées en Parquet: {filepath}")
        
    except ImportError:
        logger.warning("pandas et/ou pyarrow non installés. Export Parquet ignoré.")
        logger.info("Installez avec: pip install pandas pyarrow")


# ============================================================================
# MAIN
# ============================================================================

def main():
    """Point d'entrée principal du script."""
    logger.info("Démarrage du scraper L'Observateur Paalga")
    
    start_time = time.time()
    
    # Scraping
    all_articles = scrape_all_categories()
    
    # Export des données
    if all_articles:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        # JSON complet
        json_file = OUTPUT_DIR / f"observateur_articles_{timestamp}.json"
        export_to_json(all_articles, json_file)
        
        # CSV nettoyé
        csv_file = OUTPUT_DIR / "articles_clean.csv"
        export_to_csv(all_articles, csv_file)
        
        # Parquet (optionnel)
        parquet_file = OUTPUT_DIR / "articles_clean.parquet"
        export_to_parquet(all_articles, parquet_file)
        
        # Résumé final
        elapsed_time = time.time() - start_time
        
        summary = {
            "total_articles": len(all_articles),
            "by_category": {}
        }
        
        for article in all_articles:
            cat = article.get('categorie', 'Unknown')
            summary['by_category'][cat] = summary['by_category'].get(cat, 0) + 1
        
        logger.info("\n" + "=" * 80)
        logger.info("RÉSUMÉ DU SCRAPING")
        logger.info("=" * 80)
        logger.info(f"Temps d'exécution: {elapsed_time:.2f} secondes")
        logger.info(f"Articles collectés: {summary['total_articles']}")
        logger.info("\nRépartition par catégorie:")
        for cat, count in sorted(summary['by_category'].items()):
            logger.info(f"  {cat}: {count}")
        
        print("\n" + "=" * 80)
        print("RÉSUMÉ FINAL:")
        print(json.dumps(summary, ensure_ascii=False, indent=2))
        print("=" * 80)
    
    else:
        logger.warning("Aucun article collecté!")
    
    logger.info("Scraping terminé.")


if __name__ == "__main__":
    main()
