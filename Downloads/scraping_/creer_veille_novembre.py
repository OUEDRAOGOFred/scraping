import pandas as pd
from datetime import datetime

# Lire le CSV existant
df = pd.read_csv('data_observateur/articles_clean.csv', encoding='utf-8-sig')

# Convertir les dates en datetime
df['date_parsed'] = pd.to_datetime(df['date'], errors='coerce')

# Filtrer uniquement les articles >= 4 novembre 2024
date_limite = datetime(2024, 11, 4)
df_filtre = df[df['date_parsed'] >= date_limite].copy()

# Supprimer la colonne temporaire
df_filtre = df_filtre.drop(columns=['date_parsed'])

# Renommer les colonnes pour correspondre au format de veille
df_veille = df_filtre[['url', 'categorie', 'titre', 'date', 'auteur', 'contenu_nettoye', 'image_url']].copy()
df_veille = df_veille.rename(columns={'contenu_nettoye': 'contenu'})

# Sauvegarder le nouveau CSV de veille
df_veille.to_csv('veille_observateur.csv', index=False, encoding='utf-8-sig')

print(f"✅ Fichier veille_observateur.csv créé")
print(f"📊 {len(df_veille)} articles à partir du 4 novembre 2024")
print(f"\n📅 Dates présentes:")
print(df_veille['date'].value_counts().sort_index())
