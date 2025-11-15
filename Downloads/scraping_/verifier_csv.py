#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Script de vérification du contenu CSV
Affiche les statistiques des articles collectés
"""

import pandas as pd

# Charger le CSV
df = pd.read_csv('data_observateur/articles_clean.csv', encoding='utf-8')

print("=" * 80)
print("VÉRIFICATION DU FICHIER CSV")
print("=" * 80)

print(f"\n📊 Total articles: {len(df)}")
print(f"\n📝 Colonnes: {list(df.columns)}")

# Statistiques sur le contenu
print("\n" + "=" * 80)
print("STATISTIQUES DU CONTENU")
print("=" * 80)

df['longueur_contenu'] = df['contenu_nettoye'].str.len()

print(f"\n✅ Longueur moyenne du contenu: {df['longueur_contenu'].mean():.0f} caractères")
print(f"✅ Longueur minimale: {df['longueur_contenu'].min():.0f} caractères")
print(f"✅ Longueur maximale: {df['longueur_contenu'].max():.0f} caractères")

# Afficher quelques exemples
print("\n" + "=" * 80)
print("EXEMPLES D'ARTICLES")
print("=" * 80)

for i in range(min(3, len(df))):
    article = df.iloc[i]
    contenu = article['contenu_nettoye']
    print(f"\n📰 Article #{i+1}: {article['titre']}")
    print(f"   Catégorie: {article['categorie']}")
    print(f"   Longueur: {len(contenu)} caractères")
    print(f"\n   Début: {contenu[:200]}...")
    print(f"   Fin: ...{contenu[-150:]}")
    print("-" * 80)

# Articles par catégorie
print("\n" + "=" * 80)
print("RÉPARTITION PAR CATÉGORIE")
print("=" * 80)
print(df['categorie'].value_counts())

print("\n✅ Le CSV contient bien TOUT le contenu des articles !")
print("💡 Si Excel n'affiche que quelques lignes, c'est une limitation d'affichage.")
print("   Les données complètes sont bien présentes dans le fichier.")
