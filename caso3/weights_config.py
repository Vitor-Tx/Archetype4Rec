"""
Arquivo centralizado de constantes e hiperparâmetros matemáticos do Algoritmo Base (Caso 3 - TCC).

Todos os pesos, modificadores posicionais, bases de multiplicadores e limiares de filtro
estão reunidos aqui usando `typing.Final` para facilitar a análise matemática de sensibilidade
e a calibragem experimental no TCC mexendo em um único lugar.
"""
from __future__ import annotations
from typing import Dict, Final, FrozenSet

# Etapa 1 (questionário): pontuação semântica e pesos posicionais

# Pontuação base atribuída a cada ocorrência de uma SEMANTIC-TAG (Equação 1 do TCC)
SEMANTIC_BASE_POINTS: Final[float] = 3.0

# Modificadores somados à base conforme a posição da alternativa na questão (1º ao 4º lugar).
# Geram os pontos semânticos do jogador, que afetam o vetor arquetípico dele (C_prox), o semântico
# base e o alinhamento dos jogos. Não afetam as colunas score_* do catálogo.
POSITIONAL_SEMANTIC_MODIFIERS: Final[Dict[int, float]] = {
    1: 2.0,   # 1ª posição: 3 + 2 = 5.0 pontos base
    2: 1.0,   # 2ª posição: 3 + 1 = 4.0 pontos base
    3: 0.0,   # 3ª posição: 3 + 0 = 3.0 pontos base
    4: -1.0,  # 4ª posição: 3 - 1 = 2.0 pontos líquidos (desconto de 1.0 registrado separadamente)
}

# Base exponencial de decaimento por repetição de tag: 1 / (DECAY_BASE ** n), com n contado
# da melhor para a pior posição em que a tag apareceu (não depende da ordem das questões)
SEMANTIC_REPETITION_DECAY_BASE: Final[float] = 2.0

# Peso posicional w(p) da alternativa (1º ao 4º lugar). Cada MOD-TAG e CTG-TAG distinta soma ao
# multiplicador "1 + N" o maior peso que alcançou no questionário.
OPTION_PRIORITY_MULTIPLIERS: Final[Dict[int, float]] = {
    1: 1.00,
    2: 0.75,
    3: 0.50,
    4: 0.25,
}

# Limite máximo de alternativas que podem ser anuladas POR QUESTÃO (nas questões de ordenação)
MAX_ANNULMENTS_PER_QUESTION: Final[int] = 2

# Contradição entre questões (escolha única e ordenação): duas alternativas se contradizem se uma tem
# tag de um grupo e a outra do outro. A da questão anterior prevalece e anula a da posterior.
NEGATIVE_REVIEW_FILTER_TAGS: Final[FrozenSet[str]] = frozenset({
    "NEUTRAL-REVIEWS", "NEGATIVE-REVIEWS", "VERY-NEGATIVE-REVIEWS", "LOW-CRITICAL-ACCLAIM",
})
POSITIVE_REVIEW_FILTER_TAGS: Final[FrozenSet[str]] = frozenset({
    "POSITIVE-REVIEWS", "VERY-POSITIVE-REVIEWS", "ALL-TIME-REVIEWS", "HIGH-REVIEW-SCORE", "HIGH-VALUE",
    "REVIEW-CREDIBILITY", "REVIEW-QUALITY", "CURATOR-APPROVED", "TRUSTED-RECOMMENDATIONS",
    "HIGH-CRITICAL-ACCLAIM",
})

# Posição máxima considerada para ativar filtros positivos e EXCLUDE-* nas questões de ordenação (ex: 2 = 1º e 2º lugares)
MAX_ELIGIBLE_FILTER_POSITION: Final[int] = 2

# Multiplicadores de arquétipo (regra 1 + N)

# MOD-TAGS: base + passo × peso de cada tag distinta do arquétipo (Equação 2 do TCC)
MOD_MULTIPLIER_BASE: Final[float] = 1.0
MOD_MULTIPLIER_STEP_PER_TAG: Final[float] = 1.0
USE_POSITIONAL_WEIGHT_IN_MULTIPLIERS: Final[bool] = True

# CTG-TAGS: a mesma regra, no vetor do jogador (Equação 3) e em G_a(J), no score do jogo (Equação 8)
CTG_MULTIPLIER_BASE: Final[float] = 1.0
CTG_MULTIPLIER_STEP_PER_TAG: Final[float] = 1.0

# Etapa 2 (matching_engine): pontuação dos jogos

# Peso do alinhamento arquetípico no score final (Equação 8)
MATCHING_ARCHETYPE_WEIGHT: Final[float] = 1.0

# Se True, aplica o multiplicador (1 + N_ctg_do_arquetipo_no_jogo) sobre o score de cada arquétipo
APPLY_ARCHETYPE_CTG_MULTIPLIER: Final[bool] = True

# Expoente do C_prox (Equação 6 do TCC): 1.0 = similaridade de cosseno pura; valores maiores punem mais os jogos cuja
# proporção entre os 4 arquétipos difere da do jogador
ARCHETYPE_PROXIMITY_EXPONENT: Final[float] = 3.0

# Controle de "Jogos Esponja de Tags" (penaliza suavemente jogos que inflam dezenas de tags simultâneas):
# Acima de `TAG_SPONGE_PIVOT_COUNT` tags semânticas mapeadas no jogo, aplica divisor `(n_tags / pivot) ** exp`.
TAG_SPONGE_PIVOT_COUNT: Final[int] = 8
TAG_SPONGE_DAMPING_EXPONENT: Final[float] = 0.35

# Pontos avulsos por CTG-TAG e MOD-TAG. São 0.0 porque essas tags atuam só como multiplicadores (1 + N).
ADDITIVE_CTG_BASE_POINTS: Final[float] = 0.0
ADDITIVE_MOD_BASE_POINTS: Final[float] = 0.0

# Bônus no score final por filtro positivo atendido. É 0.0 porque os filtros só decidem quem é
# candidato (seção 3.2.2.5 do TCC).
POSITIVE_FILTER_BONUS_POINTS: Final[float] = 0.0

# Ajustes operacionais (preservação e diversificação)

# Fator de atenuação na Etapa 1 quando DIVERSIFY-RECOMMENDATIONS está ativo
STAGE1_DIVERSIFY_ATTENUATION_FACTOR: Final[float] = 0.50

# Ajustes na Etapa 2 sobre as K tags semânticas dominantes do usuário
TOP_DOMINANT_SEMANTIC_TAGS_COUNT: Final[int] = 5
PRESERVE_PREFERENCES_TOP_TAGS_BOOST: Final[float] = 1.15
DIVERSIFY_TOP_TAGS_DAMPING: Final[float] = 0.60
DIVERSIFY_SECONDARY_TAGS_BOOST: Final[float] = 1.25

# Limiares de elegibilidade (filter_engine)

# Quantidade mínima de jogos candidatos que o FilterEngine busca entregar ao MatchingEngine
# durante o relaxamento progressivo de filtros positivos (mantendo EXCLUDE-* 100% invioláveis).
MIN_CANDIDATES_TARGET: Final[int] = 100

# Volume mínimo padrão de avaliações na Steam para evitar jogos shovelware/obscuros com tags infladas.
# É automaticamente ignorado se o usuário escolher opções de nicho/indiferença a reviews ou popularidade
# (NO-REVIEW-PREFERENCE, NO-POPULARITY-PREFERENCE, LOW-REVIEW-VOLUME). LOW-POPULARITY não dispensa:
# nos testes, dispensar não melhorou o resultado.
MIN_TOTAL_REVIEWS_DEFAULT: Final[int] = 200
MIN_REVIEWS_BYPASS_TAGS: Final[FrozenSet[str]] = frozenset({
    "NO-REVIEW-PREFERENCE", "NO-POPULARITY-PREFERENCE", "LOW-REVIEW-VOLUME",
})

VERY_POSITIVE_MIN_RATIO: Final[float] = 0.80
VERY_POSITIVE_MIN_TOTAL: Final[int] = 50
POSITIVE_MIN_RATIO: Final[float] = 0.70
NEUTRAL_MAX_RATIO: Final[float] = 0.6999
NEGATIVE_MAX_RATIO: Final[float] = 0.3999

HIGH_POPULARITY_MIN_TOTAL: Final[int] = 1000
LOW_POPULARITY_MAX_TOTAL: Final[int] = 500
CREDIBLE_REVIEW_MIN_TOTAL: Final[int] = 100
ACTIVE_UPDATE_MIN_RELEASE_YEAR: Final[int] = 2020
# Volume mínimo de reviews para um lançamento recente contar como ACTIVE-UPDATE (mesmo valor de VERY_POSITIVE_MIN_TOTAL, mas independente).
ACTIVE_UPDATE_MIN_TOTAL: Final[int] = 50
