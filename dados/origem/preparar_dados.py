import pandas as pd

print("1. Lendo games.csv original...")
# IMPORTANTE: usar o games.csv extraído direto do .zip (sem abrir e salvar no Excel)
# O parâmetro escapechar='\\' resolve os JSONs de price_overview do MySQL
try:
    df_games = pd.read_csv(
        'games.csv',
        escapechar='\\',
        encoding='utf-8',
        on_bad_lines='skip',
        na_values=['\\N', 'N']
    )
except Exception as e:
    print("Tentando leitura alternativa com latin1...", e)
    df_games = pd.read_csv(
        'games.csv',
        escapechar='\\',
        encoding='latin1',
        on_bad_lines='skip',
        na_values=['\\N', 'N']
    )

# Mantém apenas as colunas necessárias e filtra somente jogos completos (type == 'game')
df_games = df_games[['app_id', 'name', 'release_date', 'is_free', 'type']]
df_games = df_games[df_games['type'] == 'game'].drop(columns=['type'])
df_games['app_id'] = pd.to_numeric(df_games['app_id'], errors='coerce')
df_games = df_games.dropna(subset=['app_id', 'name'])
df_games['app_id'] = df_games['app_id'].astype(int)
df_games['is_free'] = pd.to_numeric(df_games['is_free'], errors='coerce').fillna(0).astype(int)

print(f"Total de jogos válidos encontrados: {len(df_games)}")

print("2. Lendo reviews.csv...")
df_reviews = pd.read_csv(
    'reviews.csv',
    escapechar='\\',
    encoding='utf-8',
    on_bad_lines='skip',
    na_values=['\\N', 'N']
)
df_reviews = df_reviews[['app_id', 'review_score', 'review_score_description', 'positive', 'negative', 'total']]
df_reviews['app_id'] = pd.to_numeric(df_reviews['app_id'], errors='coerce')
for col in ['positive', 'negative', 'total', 'review_score']:
    df_reviews[col] = pd.to_numeric(df_reviews[col], errors='coerce').fillna(0).astype(int)

# Calcula porcentagem de reviews positivas (0 a 100)
df_reviews['pos_ratio'] = (df_reviews['positive'] / df_reviews['total'].replace(0, 1) * 100).round(2)

print("3. Lendo tags.csv e extraindo as tags únicas...")
df_tags = pd.read_csv(
    'tags.csv',
    escapechar='\\',
    encoding='utf-8',
    on_bad_lines='skip',
    na_values=['\\N', 'N']
)
df_tags = df_tags.dropna(subset=['app_id', 'tag'])
df_tags['app_id'] = pd.to_numeric(df_tags['app_id'], errors='coerce').astype(int)

# Extrai todas as tags únicas e a contagem de jogos por tag
unique_tags = (
    df_tags.groupby('tag')['app_id']
    .count()
    .reset_index()
    .rename(columns={'app_id': 'game_count'})
    .sort_values(by='tag')
)

unique_tags.to_csv('unique_tags.csv', index=False, encoding='utf-8')
print(f"Sucesso! Arquivo 'unique_tags.csv' gerado com {len(unique_tags)} tags únicas!")

print("4. Unificando base limpa (Jogos com pelo menos 10 reviews e com tags)...")
# Agrupa as tags de cada jogo em uma string separada por '|' (ex: "Action|FPS|PvP")
tags_agrupadas = df_tags.groupby('app_id')['tag'].apply(lambda x: '|'.join(x.astype(str))).reset_index()
tags_agrupadas.rename(columns={'tag': 'tags_list'}, inplace=True)

# Junta games + reviews + tags
df_final = df_games.merge(df_reviews, on='app_id', how='inner')
df_final = df_final.merge(tags_agrupadas, on='app_id', how='inner')

# Filtra jogos com no mínimo 10 avaliações (remove jogos fantasmas/sem dados suficientes)
df_final = df_final[df_final['total'] >= 10]
print(f"Jogos com tags e pelo menos 10 avaliações: {len(df_final)}")

print("5. Excluindo títulos pelas tags...")
TAGS_EXCLUIDAS = {
    # conteúdo adulto
    'Hentai', 'NSFW',
    # software e ferramentas
    'Utilities', 'Design & Illustration', 'Software', 'Animation & Modeling', 'Video Production',
    'Audio Production', 'Software Training', 'Photo Editing', 'Web Publishing',
    # hardware e benchmark
    'Benchmark', 'Hardware', 'Steam Machine',
    # filmes e vídeos
    'Movie', 'Documentary', 'Feature Film',
    # engines: na Steam a tag marca o jogo feito com a engine, então remove esses jogos
    'RPGMaker', 'GameMaker',
}
excluido = df_final['tags_list'].str.split('|').apply(lambda tags: not TAGS_EXCLUIDAS.isdisjoint(tags))
df_final = df_final[~excluido]
print(f"Jogos após a exclusão por tags: {len(df_final)}")

df_final.to_csv('catalogo_processado_tcc.csv', index=False, encoding='utf-8')
print(f"Catálogo salvo em 'catalogo_processado_tcc.csv' com {len(df_final)} jogos.")
print("Próximo passo, na raiz do repositório: python3 -m caso3.precompute_catalog_archetypes --catalog-csv <este arquivo>")