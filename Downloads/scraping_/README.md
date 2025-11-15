# Scraper L'Observateur Paalga

Script Python professionnel pour scraper **L'Observateur Paalga** (https://www.lobservateur.bf/)

## 🎯 Fonctionnalités

### 1. Exploration complète
- Parcours automatique des **6 catégories principales** :
  - POLITIQUE (+ sous-catégories: International, Débat, Vie des partis)
  - SOCIÉTÉ
  - ARTS & CULTURE
  - SPORTS
  - EDITORIAL
  - TECHNOLOGIE
- Gestion de la **pagination** pour collecter au minimum **50 articles par catégorie**

### 2. Extraction des données
Pour chaque article :
- ✅ **Titre**
- ✅ **Date de publication** (format ISO: YYYY-MM-DD)
- ✅ **Auteur** (si disponible)
- ✅ **Contenu complet** (brut + nettoyé)
- ✅ **Image principale** (URL)
- ✅ **Tags/Mots-clés**
- ✅ **URL de l'article**
- ✅ **Nombre de commentaires** (si disponible)
- ✅ **Engagement** (likes, partages, commentaires)

### 3. Nettoyage avancé
- Suppression du HTML (balises, scripts, styles)
- Élimination des publicités et widgets
- Normalisation du texte (espaces, ponctuation, caractères spéciaux)
- Parsing et normalisation des dates
- Gestion des valeurs manquantes

### 4. Export multiple
- **JSON** : Structure complète avec métadonnées
- **CSV** : Format tabulaire pour analyse
- **Parquet** : Format optimisé pour big data

### 5. Robustesse professionnelle
- ✅ **Retry mechanism** avec backoff exponentiel (3 tentatives)
- ✅ **Rate limiting** : délais aléatoires (1-2.5s entre requêtes)
- ✅ **User-Agent rotation** (5 agents différents)
- ✅ **Logging complet** (fichier + console)
- ✅ **Gestion des erreurs HTTP** (404, 500, timeout)

## 📦 Installation

```bash
# Cloner ou télécharger le projet
cd scraping_

# Installer les dépendances
pip install -r requirements.txt
```

## 🚀 Utilisation

```bash
python scraper_observateur_paalga.py
```

Le script va :
1. Explorer toutes les catégories et sous-catégories
2. Scraper au moins 50 articles par catégorie
3. Nettoyer et normaliser les données
4. Exporter les résultats dans le dossier `data_observateur/`

## 📊 Structure des données exportées

### JSON
```json
{
  "metadata": {
    "source": "L'Observateur Paalga",
    "url": "https://www.lobservateur.bf",
    "scraped_at": "2025-11-15T10:30:00",
    "total_articles": 350
  },
  "articles": [
    {
      "id": "a7f3b2c1d4e5...",
      "media": "L'Observateur Paalga",
      "categorie": "POLITIQUE",
      "titre": "...",
      "url": "https://...",
      "date": "2025-11-13",
      "auteur": "...",
      "image_url": "https://...",
      "tags": ["politique", "guinée"],
      "contenu_brut": "...",
      "contenu_nettoye": "...",
      "commentaires_count": 5,
      "engagement": {
        "likes": null,
        "partages": null,
        "commentaires": 5
      },
      "scraped_at": "2025-11-15T10:30:15"
    }
  ]
}
```

### CSV
Colonnes : `id`, `media`, `categorie`, `titre`, `url`, `date`, `auteur`, `image_url`, `tags`, `contenu_nettoye`, `commentaires_count`, `scraped_at`

## 📁 Fichiers générés

```
data_observateur/
├── observateur_articles_20251115_103000.json    # Export JSON horodaté
├── articles_clean.csv                           # Export CSV
├── articles_clean.parquet                       # Export Parquet (optionnel)
└── scraper_observateur.log                      # Logs d'exécution
```

## ⚙️ Configuration

Vous pouvez modifier les paramètres dans le script :

```python
# Nombre d'articles cible par catégorie
ARTICLES_PER_CATEGORY = 50

# Délais entre requêtes (secondes)
MIN_DELAY = 1.0
MAX_DELAY = 2.5

# Nombre de tentatives en cas d'erreur
MAX_RETRIES = 3
```

## 🔧 Fonctions utilitaires

- `sha1_id(title, date)` : Génère un ID unique
- `clean_html(raw_html)` : Nettoie le HTML
- `clean_text(text)` : Normalise le texte
- `format_date(raw_date)` : Parse et formate les dates
- `make_request(url)` : Requête HTTP avec retry

## 📝 Logs

Tous les événements sont loggés dans `scraper_observateur.log` :
- Début/fin du scraping
- Nombre d'articles par catégorie
- Erreurs HTTP
- Warnings et exceptions

## 🎯 Résumé final

À la fin de l'exécution, un résumé est affiché :

```json
{
  "total_articles": 350,
  "by_category": {
    "POLITIQUE": 50,
    "POLITIQUE - International": 50,
    "POLITIQUE - Débat": 50,
    "SOCIÉTÉ": 50,
    "SPORTS": 50,
    "ARTS & CULTURE": 50,
    "EDITORIAL": 50
  }
}
```

## ⚠️ Notes importantes

1. **Respect du site** : Le script intègre des délais entre requêtes pour ne pas surcharger le serveur
2. **User-Agent rotation** : Évite le blocage en simulant différents navigateurs
3. **Gestion des erreurs** : Continue le scraping même en cas d'erreur sur un article
4. **Export Parquet** : Nécessite `pandas` et `pyarrow` (optionnel)

## 🐛 Dépannage

Si vous rencontrez des erreurs :

1. Vérifiez votre connexion internet
2. Consultez le fichier `scraper_observateur.log`
3. Ajustez les délais si le site bloque les requêtes
4. Vérifiez que les dépendances sont bien installées

## 📄 Licence

Script à usage éducatif et de recherche. Respectez les conditions d'utilisation du site scraped.
