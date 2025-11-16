#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
🔄 FUSION AUTOMATIQUE - Veille L'Observateur Paalga
Fusionne les nouveaux articles scrapés avec le fichier de veille
"""

import pandas as pd
from datetime import datetime
import os

# Configuration
FICHIER_VEILLE = "veille_observateur.csv"
DOSSIER_DATA = "data_observateur"
FICHIER_SCRAPE = os.path.join(DOSSIER_DATA, "articles_clean.csv")

def fusionner_avec_veille():
    """
    Fusionne les articles scrapés avec le fichier de veille
    Évite les doublons par URL
    """
    
    print("="*70)
    print("🔄 FUSION AUTOMATIQUE - VEILLE L'OBSERVATEUR PAALGA")
    print("="*70)
    
    # 1. Vérifier l'existence des fichiers
    if not os.path.exists(FICHIER_VEILLE):
        print(f"\n❌ Fichier {FICHIER_VEILLE} introuvable!")
        return
    
    if not os.path.exists(FICHIER_SCRAPE):
        print(f"\n❌ Fichier {FICHIER_SCRAPE} introuvable!")
        print("💡 Lance d'abord: python scraper_final.py")
        return
    
    # 2. Charger les fichiers
    print(f"\n📂 Chargement des fichiers...")
    df_veille = pd.read_csv(FICHIER_VEILLE, encoding='utf-8-sig')
    df_scrape = pd.read_csv(FICHIER_SCRAPE, encoding='utf-8-sig')
    
    print(f"  📊 Veille actuelle: {len(df_veille)} articles")
    print(f"  📊 Articles scrapés: {len(df_scrape)} articles")
    
    # 3. Adapter le format du scrape pour la veille
    print(f"\n🔧 Adaptation du format...")
    
    # Colonnes nécessaires pour la veille
    colonnes_veille = ['url', 'categorie', 'titre', 'date', 'auteur', 'contenu', 'image_url']
    
    # Mapper les colonnes du scrape vers le format veille
    df_scrape_adapte = df_scrape[['url', 'categorie', 'titre', 'date', 'auteur', 'contenu_nettoye', 'image_url']].copy()
    df_scrape_adapte = df_scrape_adapte.rename(columns={'contenu_nettoye': 'contenu'})
    
    # 4. Identifier les nouveaux articles
    urls_veille = set(df_veille['url'].tolist())
    urls_scrape = set(df_scrape_adapte['url'].tolist())
    
    nouvelles_urls = urls_scrape - urls_veille
    
    print(f"\n🔍 Analyse des doublons...")
    print(f"  ✅ Nouveaux articles: {len(nouvelles_urls)}")
    print(f"  ⏭️  Articles déjà en veille: {len(urls_scrape & urls_veille)}")
    
    if len(nouvelles_urls) == 0:
        print(f"\n✅ Aucun nouvel article à ajouter. La veille est à jour!")
        return
    
    # 5. Filtrer les nouveaux articles
    df_nouveaux = df_scrape_adapte[df_scrape_adapte['url'].isin(nouvelles_urls)].copy()
    
    # 6. Ajouter au fichier de veille
    print(f"\n💾 Ajout des nouveaux articles à {FICHIER_VEILLE}...")
    df_nouveaux.to_csv(FICHIER_VEILLE, mode='a', header=False, index=False, encoding='utf-8-sig')
    
    # 7. Statistiques finales
    df_veille_final = pd.read_csv(FICHIER_VEILLE, encoding='utf-8-sig')
    
    print(f"\n📊 STATISTIQUES FINALES")
    print("="*70)
    print(f"  📰 Total articles en veille: {len(df_veille_final)}")
    print(f"  ➕ Articles ajoutés: {len(nouvelles_urls)}")
    
    # Afficher aperçu des nouveaux articles
    if len(df_nouveaux) > 0:
        print(f"\n📰 Aperçu des nouveaux articles:")
        for i, row in df_nouveaux.head(5).iterrows():
            print(f"  {i+1}. {row['titre'][:70]}... ({row['date']})")
        
        if len(df_nouveaux) > 5:
            print(f"  ... et {len(df_nouveaux) - 5} autres")
    
    # Répartition par catégorie
    print(f"\n📂 Répartition par catégorie:")
    print(df_veille_final['categorie'].value_counts().to_string())
    
    print("\n" + "="*70)
    print("🎉 FUSION TERMINÉE AVEC SUCCÈS!")
    print("="*70)
    print(f"\n💡 Prochaine étape: Lance 'python scraper_final.py' pour collecter de nouveaux articles")


if __name__ == "__main__":
    fusionner_avec_veille()
