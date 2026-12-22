from typing import Dict, FrozenSet, Set, Tuple
from caso3.models import (
    ArchetypeDefinition,
    ArchetypeId,
    OptionData,
    Questionnaire,
    QuestionData,
    Temperament,
)

# Quadro 1 do TCC
ARCHETYPE_MATRIX: Dict[ArchetypeId, ArchetypeDefinition] = {
    ArchetypeId.HERO: ArchetypeDefinition(
        archetype_id=ArchetypeId.HERO,
        temperament=Temperament.CHOLERIC,
        ctg_tags={"COMBAT-FIGHTING", "SHOOTER", "RACING"},
        mod_tags={"DIFFICULTY", "COMPETITION", "INTENSITY", "FAST-PACE"},
        semantic_tags={
            "COMBAT", "COMPETITION", "CHALLENGE", "MASTERY", "REFLEX",
            "ACTION", "AGGRESSION", "POWER", "PRECISION", "ADRENALINE",
        },
    ),
    ArchetypeId.JESTER: ArchetypeDefinition(
        archetype_id=ArchetypeId.JESTER,
        temperament=Temperament.SANGUINE,
        ctg_tags={"ACTION-ADVENTURE", "PLATFORM", "SPORTS"},
        mod_tags={"MULTIPLAYER", "POPULARITY", "FUNNY", "ACCESSIBILITY"},
        semantic_tags={
            "PLAYFULNESS", "HUMOR", "SOCIAL", "COOPERATION", "MOVEMENT",
            "DEXTERITY", "SPECTACLE", "CHAOS", "CREATIVITY", "ACCESSIBILITY",
        },
    ),
    ArchetypeId.EXPLORER: ArchetypeDefinition(
        archetype_id=ArchetypeId.EXPLORER,
        temperament=Temperament.MELANCHOLIC,
        ctg_tags={"PUZZLE", "ROLE-PLAYING", "SURVIVAL"},
        mod_tags={"NARRATIVE", "ATMOSPHERE", "DISCOVERY", "REPLAYABILITY"},
        semantic_tags={
            "EXPLORATION", "MYSTERY", "NARRATIVE", "EMOTION", "ATMOSPHERE",
            "DISCOVERY", "SURVIVAL", "LORE", "IMMERSION", "EXPERIMENTATION",
            "EXISTENTIALISM",
        },
    ),
    ArchetypeId.SAGE: ArchetypeDefinition(
        archetype_id=ArchetypeId.SAGE,
        temperament=Temperament.PHLEGMATIC,
        ctg_tags={"SIMULATION", "STRATEGY", "THRILLER"},
        mod_tags={"RELAXATION", "PLANNING", "EVALUATIONS", "TENSION"},
        semantic_tags={
            "TRANQUILITY", "COZY", "CONTEMPLATION", "MANAGEMENT", "PLANNING",
            "SYSTEMS", "INVESTIGATION", "SUSPENSE", "ORDER", "ROUTINE",
        },
    ),
}

POSITIVE_FILTER_TAGS_CATALOG: Set[str] = {
    # Mecânica, compromisso e escala
    "LOW-DIFFICULTY",
    "LONG-PLAYTIME",
    "SHORT-PLAYTIME",
    "LOW-COMMITMENT",
    "OPEN-WORLD",
    "HIGH-PLAYER-COUNT",
    "LOW-POPULARITY",
    # Modelo de negócio, reviews e modo de jogo
    "FREE-TO-PLAY",
    "FREE-TO-PLAY-ONLY",
    "PAY-TO-PLAY",
    "VERY-POSITIVE-REVIEWS",
    "POSITIVE-REVIEWS",
    "NEUTRAL-REVIEWS",
    "NEGATIVE-REVIEWS",
    "VERY-NEGATIVE-REVIEWS",
    "RECENT-REVIEWS",
    "ALL-TIME-REVIEWS",
    "LOW-REVIEW-VOLUME",
    "REVIEW-CREDIBILITY",
    "REVIEW-QUALITY",
    "HIGH-REVIEW-SCORE",
    "HIGH-VALUE",
    "HIGH-CRITICAL-ACCLAIM",
    "LOW-CRITICAL-ACCLAIM",
    "CURATOR-APPROVED",
    "TRUSTED-RECOMMENDATIONS",
    "ACTIVE-UPDATE",
    "SINGLEPLAYER",
    "MULTIPLAYER",
}

EXCLUDE_TAGS_CATALOG: Set[str] = {
    "EXCLUDE-HORROR",
    "EXCLUDE-HIGH-TENSION",
    "EXCLUDE-COMPETITIVE",
    "EXCLUDE-PVP",
    "EXCLUDE-MMO",
    "EXCLUDE-HARDCORE",
    "EXCLUDE-SLOW-PACED",
    "EXCLUDE-CONTEMPLATIVE",
    "EXCLUDE-LONG-PLAYTIME",
    "EXCLUDE-HIGH-COMMITMENT",
}

OPERATIONAL_FLAGS: Set[str] = {
    "PRESERVE-PREVIOUS-PREFERENCES",
    "DIVERSIFY-RECOMMENDATIONS",
    "REDUCE-PREVIOUS-PREFERENCES",
    "NO-ADDITIONAL-PREFERENCE",
    "NO-POPULARITY-PREFERENCE",
    "NO-REVIEW-PREFERENCE",
    "NO-PRICE-PREFERENCE",
    "NO-PRICE-RESTRICTION",
}

# MOD-TAGs de verdade: só as que entram no multiplicador 1 + N de algum arquétipo.
ARCHETYPE_MOD_TAGS: FrozenSet[str] = frozenset().union(
    *(a.mod_tags for a in ARCHETYPE_MATRIX.values())
)


def _build_option(
    question_id: int,
    option_number: int,
    text: str,
    ctg_tags: Tuple[str, ...] = (),
    mod_tags: Tuple[str, ...] = (),
    semantic_tags: Tuple[str, ...] = (),
    filter_tags: Tuple[str, ...] = (),
    exclude_tags: Tuple[str, ...] = (),
    operational_flags: Tuple[str, ...] = (),
) -> OptionData:
    """
    Construtor auxiliar: confere se MOD-TAGs, filtros, exclusões e instruções operacionais estão no
    campo certo (SEMANTIC-TAGs e CTG-TAGs não são conferidas); `mod_tags` só aceita MOD-TAGs da
    matriz de arquétipos. MULTIPLAYER é MOD-TAG do Bobo e também filtro de modo de
    jogo, por isso aparece nos dois campos.
    """
    for field_name, tags, allowed in (
        ("mod_tags", mod_tags, ARCHETYPE_MOD_TAGS),
        ("filter_tags", filter_tags, POSITIVE_FILTER_TAGS_CATALOG),
        ("exclude_tags", exclude_tags, EXCLUDE_TAGS_CATALOG),
        ("operational_flags", operational_flags, OPERATIONAL_FLAGS),
    ):
        for tag in tags:
            if tag not in allowed:
                raise ValueError(f"Q{question_id}_A{option_number}: {tag!r} não é de {field_name}")

    return OptionData(
        option_id=f"Q{question_id}_A{option_number}",
        question_id=question_id,
        option_number=option_number,
        text=text,
        ctg_tags=ctg_tags,
        mod_tags=mod_tags,
        semantic_tags=semantic_tags,
        filter_tags=filter_tags,
        exclude_tags=exclude_tags,
        operational_flags=operational_flags,
    )


# Questionário 1 (original, Apêndice A do TCC)
QUESTIONNAIRE_QUESTIONS: Tuple[QuestionData, ...] = (
    QuestionData(
        question_id=1,
        prompt="Qual opção melhor descreve seu mood no momento?",
        options=(
            _build_option(
                question_id=1,
                option_number=1,
                text="Animado, a fim de algum jogo de ação e com gente",
                ctg_tags=("ACTION-ADVENTURE",),
                mod_tags=("MULTIPLAYER",),
                semantic_tags=("PLAYFULNESS", "SOCIAL", "COOPERATION"),
                filter_tags=("MULTIPLAYER",),
            ),
            _build_option(
                question_id=1,
                option_number=2,
                text="Competitivo, alguma adrenalina cairia bem",
                ctg_tags=("COMBAT-FIGHTING", "SHOOTER"),
                mod_tags=("COMPETITION", "INTENSITY"),
                semantic_tags=("COMPETITION", "CHALLENGE", "MASTERY", "ADRENALINE"),
            ),
            _build_option(
                question_id=1,
                option_number=3,
                text="Introspectivo, a fim de algo mais denso ou melancólico",
                ctg_tags=("ROLE-PLAYING",),
                mod_tags=("NARRATIVE", "ATMOSPHERE"),
                semantic_tags=("EMOTION", "NARRATIVE", "ATMOSPHERE", "IMMERSION", "EXISTENTIALISM"),
            ),
            _build_option(
                question_id=1,
                option_number=4,
                text="Relaxado, quero ficar de boa e não me estressar (cosy, idle, etc)",
                ctg_tags=(),
                mod_tags=("RELAXATION",),
                semantic_tags=("TRANQUILITY", "COZY", "CONTEMPLATION", "ACCESSIBILITY"),
                filter_tags=("LOW-DIFFICULTY",),
            ),
        ),
    ),
    QuestionData(
        question_id=2,
        prompt="Qual atmosfera de jogo te parece mais convidativa agora?",
        options=(
            _build_option(
                question_id=2,
                option_number=1,
                text="Épica e desafiadora",
                ctg_tags=("ROLE-PLAYING",),
                mod_tags=("DIFFICULTY",),
                semantic_tags=("CHALLENGE", "POWER"),
            ),
            _build_option(
                question_id=2,
                option_number=2,
                text="Misteriosa e introspectiva",
                ctg_tags=(),
                mod_tags=("ATMOSPHERE",),
                semantic_tags=("MYSTERY", "INVESTIGATION", "ATMOSPHERE", "IMMERSION", "EXPLORATION"),
            ),
            _build_option(
                question_id=2,
                option_number=3,
                text="Leve e engraçada",
                ctg_tags=(),
                mod_tags=("FUNNY",),
                semantic_tags=("HUMOR", "PLAYFULNESS", "CHAOS", "ACCESSIBILITY"),
            ),
            _build_option(
                question_id=2,
                option_number=4,
                text="Tranquila e contemplativa",
                ctg_tags=(),
                mod_tags=("RELAXATION",),
                semantic_tags=("TRANQUILITY", "COZY", "CONTEMPLATION"),
            ),
        ),
    ),
    QuestionData(
        question_id=3,
        prompt="Qual dos cenários melhor descreve a sua experiência de jogo?",
        options=(
            _build_option(
                question_id=3,
                option_number=1,
                text="Jogos populares e com comunidades ativas!",
                ctg_tags=(),
                mod_tags=("POPULARITY", "MULTIPLAYER"),
                semantic_tags=("SOCIAL",),
                filter_tags=("HIGH-PLAYER-COUNT", "MULTIPLAYER"),
            ),
            _build_option(
                question_id=3,
                option_number=2,
                text="Jogos sólidos e com atualizações constantes!",
                ctg_tags=(),
                mod_tags=("EVALUATIONS",),
                semantic_tags=(),
                filter_tags=(
                    "ACTIVE-UPDATE",
                    "POSITIVE-REVIEWS",
                    "VERY-POSITIVE-REVIEWS",
                    "RECENT-REVIEWS",
                ),
            ),
            _build_option(
                question_id=3,
                option_number=3,
                text="Jogos artísticos e bem recebidos pela crítica!",
                ctg_tags=(),
                mod_tags=("EVALUATIONS",),
                semantic_tags=("CREATIVITY", "EXPERIMENTATION", "ATMOSPHERE"),
                filter_tags=("HIGH-CRITICAL-ACCLAIM",),
            ),
            _build_option(
                question_id=3,
                option_number=4,
                text="Jogos de nicho, alternativos e underground!",
                ctg_tags=(),
                # "Nicho" não quer dizer mal avaliado: sem NEUTRAL/NEGATIVE/VERY-NEGATIVE-REVIEWS.
                mod_tags=(),
                semantic_tags=("EXPERIMENTATION", "CREATIVITY", "EXISTENTIALISM"),
                filter_tags=("LOW-POPULARITY", "LOW-REVIEW-VOLUME"),
            ),
        ),
    ),
    QuestionData(
        question_id=4,
        prompt="Você prefere uma recomendação pra jogar agora, ou algo pra guardar?",
        options=(
            _build_option(
                question_id=4,
                option_number=1,
                text="Quero jogar agora mesmo",
                ctg_tags=(),
                mod_tags=("FAST-PACE",),
                semantic_tags=(),
                filter_tags=("LOW-COMMITMENT", "SHORT-PLAYTIME", "FREE-TO-PLAY", "LOW-DIFFICULTY"),
                exclude_tags=("EXCLUDE-HARDCORE", "EXCLUDE-COMPETITIVE", "EXCLUDE-MMO"),
            ),
            _build_option(
                question_id=4,
                option_number=2,
                text="Quero planejar com calma pra jogar depois",
                ctg_tags=("ROLE-PLAYING", "STRATEGY"),
                mod_tags=("PLANNING",),
                semantic_tags=("NARRATIVE", "PLANNING", "IMMERSION", "MANAGEMENT"),
                filter_tags=("LONG-PLAYTIME",),
            ),
            _build_option(
                question_id=4,
                option_number=3,
                text="Só quero explorar as opções, sem compromisso",
                ctg_tags=(),
                mod_tags=("DISCOVERY",),
                semantic_tags=("EXPLORATION", "DISCOVERY"),
                operational_flags=("NO-ADDITIONAL-PREFERENCE",),
            ),
            _build_option(
                question_id=4,
                option_number=4,
                text="Quero montar uma lista pra ir jogando aos poucos ou recomendar para alguém",
                ctg_tags=(),
                mod_tags=("PLANNING",),
                semantic_tags=("PLANNING", "DISCOVERY"),
                operational_flags=("NO-ADDITIONAL-PREFERENCE",),
            ),
        ),
    ),
    QuestionData(
        question_id=5,
        prompt="Quando termina, ou quase termina um jogo que gostou muito, o que você costuma fazer?",
        options=(
            _build_option(
                question_id=5,
                option_number=1,
                text="Rejogo o mesmo, ainda tenho muito o que explorar ali",
                ctg_tags=(),
                mod_tags=("REPLAYABILITY",),
                semantic_tags=("EXPLORATION", "DISCOVERY"),
            ),
            _build_option(
                question_id=5,
                option_number=2,
                text="Busco algo parecido, da mesma vibe",
                ctg_tags=(),
                mod_tags=(),
                semantic_tags=(),
                operational_flags=("PRESERVE-PREVIOUS-PREFERENCES",),
            ),
            _build_option(
                question_id=5,
                option_number=3,
                text="Busco algo totalmente diferente!",
                ctg_tags=(),
                mod_tags=(),
                semantic_tags=("EXPERIMENTATION", "DISCOVERY"),
                operational_flags=("DIVERSIFY-RECOMMENDATIONS", "REDUCE-PREVIOUS-PREFERENCES"),
            ),
            _build_option(
                question_id=5,
                option_number=4,
                text="Dou um tempo sem jogar nada",
                ctg_tags=(),
                mod_tags=(),
                semantic_tags=("CONTEMPLATION", "NARRATIVE", "EXISTENTIALISM"),
            ),
        ),
    ),
    QuestionData(
        question_id=6,
        prompt="Qual frase melhor descreve sua relação com jogos populares?",
        is_single_choice=True,
        options=(
            _build_option(
                question_id=6,
                option_number=1,
                text="Se tiver hypado, eu já quero jogar!",
                ctg_tags=(),
                mod_tags=("POPULARITY",),
                semantic_tags=(),
                filter_tags=("HIGH-PLAYER-COUNT",),
            ),
            _build_option(
                question_id=6,
                option_number=2,
                text="Prefiro decidir por mim mesmo, hypado ou não.",
                ctg_tags=(),
                mod_tags=(),
                semantic_tags=(),
                operational_flags=("NO-POPULARITY-PREFERENCE",),
            ),
            _build_option(
                question_id=6,
                option_number=3,
                text="Prefiro o que influencers ou críticos de jogos que eu apoio recomendam (metacritic alto)",
                ctg_tags=(),
                mod_tags=("EVALUATIONS",),
                semantic_tags=(),
                filter_tags=(
                    "HIGH-CRITICAL-ACCLAIM",
                    "CURATOR-APPROVED",
                    "TRUSTED-RECOMMENDATIONS",
                ),
            ),
            _build_option(
                question_id=6,
                option_number=4,
                text="Eu gosto justamente do que a galera odeia ou fala pouco.",
                ctg_tags=(),
                mod_tags=(),
                semantic_tags=("EXPERIMENTATION",),
                filter_tags=(
                    "LOW-POPULARITY",
                    "LOW-CRITICAL-ACCLAIM",
                    "NEUTRAL-REVIEWS",
                    "NEGATIVE-REVIEWS",
                    "VERY-NEGATIVE-REVIEWS",
                ),
            ),
        ),
    ),
    QuestionData(
        question_id=7,
        prompt="Diante de um obstáculo difícil num jogo, você costuma:",
        options=(
            _build_option(
                question_id=7,
                option_number=1,
                text="Tentar de novo até vencer, mesmo que leve horas.",
                ctg_tags=(),
                mod_tags=("DIFFICULTY",),
                semantic_tags=("MASTERY", "CHALLENGE"),
            ),
            _build_option(
                question_id=7,
                option_number=2,
                text="Procurar uma rota alternativa ou que ninguém explorou",
                ctg_tags=(),
                mod_tags=("DISCOVERY",),
                semantic_tags=("EXPLORATION", "DISCOVERY", "EXPERIMENTATION"),
            ),
            _build_option(
                question_id=7,
                option_number=3,
                text="Rir da situação e seguir sem me apegar demais",
                ctg_tags=(),
                mod_tags=("FUNNY",),
                semantic_tags=("HUMOR", "PLAYFULNESS", "CHAOS"),
            ),
            _build_option(
                question_id=7,
                option_number=4,
                text="Pedir ajuda ou ver um guia, sem drama",
                ctg_tags=(),
                mod_tags=("ACCESSIBILITY",),
                semantic_tags=("COOPERATION", "ACCESSIBILITY"),
                filter_tags=("LOW-DIFFICULTY",),
            ),
        ),
    ),
    QuestionData(
        question_id=8,
        prompt="Quais tipos de jogos você definitivamente evita?",
        is_single_choice=True,
        options=(
            _build_option(
                question_id=8,
                option_number=1,
                text="Jogos muito lentos ou contemplativos demais",
                ctg_tags=(),
                mod_tags=(),
                semantic_tags=(),
                exclude_tags=("EXCLUDE-SLOW-PACED", "EXCLUDE-CONTEMPLATIVE"),
            ),
            _build_option(
                question_id=8,
                option_number=2,
                text="Jogos competitivos ou centrados em PvP",
                ctg_tags=(),
                mod_tags=(),
                semantic_tags=(),
                exclude_tags=("EXCLUDE-COMPETITIVE", "EXCLUDE-PVP"),
            ),
            _build_option(
                question_id=8,
                option_number=3,
                text="Jogos de terror ou tensão constante",
                ctg_tags=(),
                mod_tags=(),
                semantic_tags=(),
                exclude_tags=("EXCLUDE-HORROR", "EXCLUDE-HIGH-TENSION"),
            ),
            _build_option(
                question_id=8,
                option_number=4,
                text="Jogos muito longos ou que exigem dedicação demais",
                ctg_tags=(),
                mod_tags=(),
                semantic_tags=(),
                exclude_tags=("EXCLUDE-LONG-PLAYTIME", "EXCLUDE-HIGH-COMMITMENT"),
            ),
        ),
    ),
    QuestionData(
        question_id=9,
        prompt="O que mais tem te prendido em jogos, nos últimos tempos?",
        options=(
            _build_option(
                question_id=9,
                option_number=1,
                text="História ou narrativa envolvente",
                ctg_tags=("ROLE-PLAYING",),
                mod_tags=("NARRATIVE",),
                semantic_tags=("NARRATIVE", "LORE", "EMOTION", "IMMERSION"),
            ),
            _build_option(
                question_id=9,
                option_number=2,
                text="Fator recompensa: mecânicas difíceis de dominar",
                ctg_tags=(),
                mod_tags=("DIFFICULTY",),
                semantic_tags=("MASTERY", "CHALLENGE"),
            ),
            _build_option(
                question_id=9,
                option_number=3,
                text="Um mundo enorme e rico de se explorar",
                ctg_tags=(),
                mod_tags=("DISCOVERY",),
                semantic_tags=("EXPLORATION", "DISCOVERY", "LORE", "IMMERSION"),
                filter_tags=("OPEN-WORLD",),
            ),
            _build_option(
                question_id=9,
                option_number=4,
                text="Experiência multijogador ou com amigos!",
                ctg_tags=(),
                mod_tags=("MULTIPLAYER",),
                semantic_tags=("SOCIAL", "COOPERATION"),
                filter_tags=("MULTIPLAYER",),
            ),
        ),
    ),
    QuestionData(
        question_id=10,
        prompt="Você se importa com a qualificação das avaliações de usuários sobre um jogo?",
        is_single_choice=True,
        options=(
            _build_option(
                question_id=10,
                option_number=1,
                text="Sim, prefiro jogos bem avaliados",
                ctg_tags=(),
                mod_tags=("EVALUATIONS",),
                semantic_tags=(),
                filter_tags=("VERY-POSITIVE-REVIEWS", "POSITIVE-REVIEWS", "ALL-TIME-REVIEWS"),
            ),
            _build_option(
                question_id=10,
                option_number=2,
                text="Em parte, se forem bem embasadas",
                ctg_tags=(),
                mod_tags=("EVALUATIONS",),
                semantic_tags=(),
                filter_tags=("REVIEW-CREDIBILITY", "REVIEW-QUALITY", "ALL-TIME-REVIEWS"),
            ),
            _build_option(
                question_id=10,
                option_number=3,
                text="Só se for a opinião de curadores ou amigos que concordo",
                ctg_tags=(),
                mod_tags=("EVALUATIONS",),
                semantic_tags=(),
                filter_tags=("CURATOR-APPROVED", "TRUSTED-RECOMMENDATIONS"),
            ),
            _build_option(
                question_id=10,
                option_number=4,
                text="Quase nunca, costumo decidir por outros fatores",
                ctg_tags=(),
                mod_tags=(),
                semantic_tags=(),
                operational_flags=("NO-REVIEW-PREFERENCE",),
            ),
        ),
    ),
    QuestionData(
        question_id=11,
        prompt="Sobre pagar por jogos:",
        is_single_choice=True,
        options=(
            _build_option(
                question_id=11,
                option_number=1,
                text="Só pago se for muito bom!",
                ctg_tags=(),
                mod_tags=("EVALUATIONS",),
                semantic_tags=(),
                filter_tags=(
                    "POSITIVE-REVIEWS",
                    "VERY-POSITIVE-REVIEWS",
                    "HIGH-REVIEW-SCORE",
                    "HIGH-VALUE",
                ),
            ),
            _build_option(
                question_id=11,
                option_number=2,
                text="No momento eu só jogaria algo grátis ou free-to-play",
                ctg_tags=(),
                mod_tags=(),
                semantic_tags=(),
                filter_tags=("FREE-TO-PLAY", "FREE-TO-PLAY-ONLY"),
            ),
            _build_option(
                question_id=11,
                option_number=3,
                text="Tanto faz, o que importa é o jogo",
                ctg_tags=(),
                mod_tags=(),
                semantic_tags=(),
                operational_flags=("NO-PRICE-PREFERENCE",),
            ),
            _build_option(
                question_id=11,
                option_number=4,
                text="Se for o que eu quero, eu pago sem pensar duas vezes!",
                ctg_tags=(),
                mod_tags=(),
                semantic_tags=(),
                operational_flags=("NO-PRICE-RESTRICTION",),
            ),
        ),
    ),
    QuestionData(
        question_id=12,
        prompt="No fundo, o que mais te leva a pedir uma recomendação agora?",
        options=(
            _build_option(
                question_id=12,
                option_number=1,
                text="Quero algo que teste minhas habilidades de verdade",
                ctg_tags=(),
                mod_tags=("DIFFICULTY",),
                semantic_tags=("MASTERY", "CHALLENGE", "PRECISION"),
            ),
            _build_option(
                question_id=12,
                option_number=2,
                text="Quero descobrir algum título ou gosto que eu nunca imaginei que existia",
                ctg_tags=(),
                mod_tags=("DISCOVERY",),
                semantic_tags=("DISCOVERY", "EXPERIMENTATION"),
                filter_tags=("LOW-POPULARITY",),
                operational_flags=("DIVERSIFY-RECOMMENDATIONS",),
            ),
            _build_option(
                question_id=12,
                option_number=3,
                text="Quero algo social, pra jogar ou comentar com alguém!",
                ctg_tags=(),
                mod_tags=("MULTIPLAYER",),
                semantic_tags=("SOCIAL", "COOPERATION"),
                filter_tags=("MULTIPLAYER",),
            ),
            _build_option(
                question_id=12,
                option_number=4,
                text="Só quero matar o tempo sem pensar muito",
                ctg_tags=(),
                mod_tags=("RELAXATION",),
                semantic_tags=("TRANQUILITY", "ACCESSIBILITY"),
                filter_tags=("LOW-COMMITMENT", "LOW-DIFFICULTY", "SHORT-PLAYTIME"),
            ),
        ),
    ),
)

# Questionário 2 (casos/caso3/Novos Questionários.pdf)
_QUESTIONS_2: Tuple[QuestionData, ...] = (
    QuestionData(
        question_id=1,
        prompt=(
            "O que mais costuma determinar se você continuará tentando uma atividade depois de várias tentativas frustradas?"
        ),
        options=(
            _build_option(
                question_id=1,
                option_number=1,
                text="A satisfação de finalmente dominar algo que parecia impossível.",
                ctg_tags=(),
                mod_tags=("DIFFICULTY",),
                semantic_tags=("MASTERY", "CHALLENGE"),
            ),
            _build_option(
                question_id=1,
                option_number=2,
                text=(
                    "A possibilidade de descobrir que existe uma maneira diferente de resolver o problema."
                ),
                ctg_tags=(),
                mod_tags=("DISCOVERY",),
                semantic_tags=("EXPLORATION", "DISCOVERY", "EXPERIMENTATION"),
            ),
            _build_option(
                question_id=1,
                option_number=3,
                text=(
                    "A capacidade de transformar os imprevistos em momentos divertidos, sem levar tudo tão a sério."
                ),
                ctg_tags=(),
                mod_tags=("FUNNY",),
                semantic_tags=("HUMOR", "PLAYFULNESS", "CHAOS"),
            ),
            _build_option(
                question_id=1,
                option_number=4,
                text=(
                    "A vontade de aproveitar a experiência sem precisar superar obstáculos excessivamente exigentes."
                ),
                ctg_tags=(),
                mod_tags=("ACCESSIBILITY",),
                semantic_tags=("COOPERATION", "ACCESSIBILITY"),
                filter_tags=("LOW-DIFFICULTY",),
            ),
        ),
    ),
    QuestionData(
        question_id=2,
        prompt=(
            "O que costuma fazer uma experiência permanecer na sua memória mesmo muito tempo depois de terminada?"
        ),
        options=(
            _build_option(
                question_id=2,
                option_number=1,
                text=(
                    "Os acontecimentos, personagens e conflitos que me fizeram criar algum vínculo com aquele universo."
                ),
                ctg_tags=("ROLE-PLAYING",),
                mod_tags=("NARRATIVE",),
                semantic_tags=("NARRATIVE", "LORE", "EMOTION", "IMMERSION"),
            ),
            _build_option(
                question_id=2,
                option_number=2,
                text=(
                    "A sensação de ter conquistado algo que exigiu bastante habilidade e dedicação."
                ),
                ctg_tags=(),
                mod_tags=("DIFFICULTY",),
                semantic_tags=("MASTERY", "CHALLENGE"),
            ),
            _build_option(
                question_id=2,
                option_number=3,
                text=(
                    "A liberdade que tive para conhecer lugares, descobrir segredos e construir minhas próprias experiências."
                ),
                ctg_tags=(),
                mod_tags=("DISCOVERY",),
                semantic_tags=("EXPLORATION", "DISCOVERY", "LORE", "IMMERSION"),
                filter_tags=("OPEN-WORLD",),
            ),
            _build_option(
                question_id=2,
                option_number=4,
                text="As pessoas que conheci e as situações que vivenciei junto delas.",
                ctg_tags=(),
                mod_tags=("MULTIPLAYER",),
                semantic_tags=("SOCIAL", "COOPERATION"),
                filter_tags=("MULTIPLAYER",),
            ),
        ),
    ),
    QuestionData(
        question_id=3,
        prompt=(
            "Se você pudesse escolher o próximo jogo sem considerar nenhuma recomendação externa, qual seria sua primeira inclinação?"
        ),
        options=(
            _build_option(
                question_id=3,
                option_number=1,
                text=(
                    "Uma aventura movimentada, com possibilidades de interação, cooperação e diversão compartilhada."
                ),
                ctg_tags=("ACTION-ADVENTURE",),
                mod_tags=("MULTIPLAYER",),
                semantic_tags=("PLAYFULNESS", "SOCIAL", "COOPERATION"),
                filter_tags=("MULTIPLAYER",),
            ),
            _build_option(
                question_id=3,
                option_number=2,
                text=(
                    "Uma experiência de combate intenso, em que a habilidade individual seja constantemente colocada à prova."
                ),
                ctg_tags=("COMBAT-FIGHTING", "SHOOTER"),
                mod_tags=("COMPETITION", "INTENSITY"),
                semantic_tags=("COMPETITION", "CHALLENGE", "MASTERY", "ADRENALINE"),
            ),
            _build_option(
                question_id=3,
                option_number=3,
                text=(
                    "Uma jornada de interpretação e descoberta, com profundidade narrativa e atmosfera marcante."
                ),
                ctg_tags=("ROLE-PLAYING",),
                mod_tags=("NARRATIVE", "ATMOSPHERE"),
                semantic_tags=("EMOTION", "NARRATIVE", "ATMOSPHERE", "IMMERSION", "EXISTENTIALISM"),
            ),
            _build_option(
                question_id=3,
                option_number=4,
                text=(
                    "Uma atividade confortável, que possa acompanhar sem cobranças ou pressão por desempenho."
                ),
                ctg_tags=(),
                mod_tags=("RELAXATION",),
                semantic_tags=("TRANQUILITY", "COZY", "CONTEMPLATION", "ACCESSIBILITY"),
                filter_tags=("LOW-DIFFICULTY",),
            ),
        ),
    ),
    QuestionData(
        question_id=4,
        prompt=(
            "Qual destas possibilidades mais despertaria seu interesse em uma experiência de exploração?"
        ),
        options=(
            _build_option(
                question_id=4,
                option_number=1,
                text=(
                    "Investigar acontecimentos inexplicáveis e tentar compreender o que está oculto naquele universo."
                ),
                ctg_tags=(),
                mod_tags=("ATMOSPHERE",),
                semantic_tags=(
                    "MYSTERY",
                    "INVESTIGATION",
                    "ATMOSPHERE",
                    "IMMERSION",
                    "EXPLORATION",
                ),
            ),
            _build_option(
                question_id=4,
                option_number=2,
                text=(
                    "Percorrer uma sequência de acontecimentos imprevisíveis, com situações absurdas e personagens caricatos."
                ),
                ctg_tags=(),
                mod_tags=("FUNNY",),
                semantic_tags=("HUMOR", "PLAYFULNESS", "CHAOS", "ACCESSIBILITY"),
            ),
            _build_option(
                question_id=4,
                option_number=3,
                text=(
                    "Conhecer ambientes acolhedores, observar pequenas mudanças e apreciar a rotina daquele mundo."
                ),
                ctg_tags=(),
                mod_tags=("RELAXATION",),
                semantic_tags=("TRANQUILITY", "COZY", "CONTEMPLATION"),
            ),
            _build_option(
                question_id=4,
                option_number=4,
                text=(
                    "Rasgar uma história linear, atropelando os acontecimentos na base do instinto e do ambiente"
                ),
                ctg_tags=(),
                mod_tags=("FAST-PACE",),
                semantic_tags=(
                    "ACTION",
                    "AGGRESSION",
                    "ADRENALINE",
                    "REFLEX",
                    "POWER",
                ),
            ),
        ),
    ),
    QuestionData(
        question_id=5,
        prompt=(
            "Quando você percebe que está ficando saturado de um determinado estilo de jogo, o que costuma fazer?"
        ),
        options=(
            _build_option(
                question_id=5,
                option_number=1,
                text=(
                    "Procuro outro título com características semelhantes, mas que apresente novas possibilidades."
                ),
                ctg_tags=(),
                mod_tags=(),
                semantic_tags=(),
                operational_flags=("PRESERVE-PREVIOUS-PREFERENCES",),
            ),
            _build_option(
                question_id=5,
                option_number=2,
                text=(
                    "Retorno a experiências anteriores, procurando aproveitar aquilo que ainda não explorei."
                ),
                ctg_tags=(),
                mod_tags=("REPLAYABILITY",),
                semantic_tags=("EXPLORATION", "DISCOVERY"),
            ),
            _build_option(
                question_id=5,
                option_number=3,
                text=(
                    "Procuro deliberadamente um gênero ou proposta que normalmente não faria parte das minhas escolhas."
                ),
                ctg_tags=(),
                mod_tags=(),
                semantic_tags=("EXPERIMENTATION", "DISCOVERY"),
                operational_flags=("DIVERSIFY-RECOMMENDATIONS", "REDUCE-PREVIOUS-PREFERENCES"),
            ),
            _build_option(
                question_id=5,
                option_number=4,
                text="Simplesmente interrompo minha busca por novos jogos durante algum tempo.",
                ctg_tags=(),
                mod_tags=(),
                semantic_tags=("CONTEMPLATION", "NARRATIVE", "EXISTENTIALISM"),
            ),
        ),
    ),
    QuestionData(
        question_id=6,
        prompt=(
            "Imagine que você tem uma noite inteira disponível, mas ainda não decidiu o que fazer. Qual seria sua disposição?"
        ),
        is_single_choice=True,
        options=(
            _build_option(
                question_id=6,
                option_number=1,
                text=(
                    "Gostaria de uma experiência rápida, que oferecesse diversão sem exigir muito planejamento ou comprometimento."
                ),
                ctg_tags=(),
                mod_tags=("FAST-PACE",),
                semantic_tags=(),
                filter_tags=("LOW-COMMITMENT", "SHORT-PLAYTIME", "FREE-TO-PLAY", "LOW-DIFFICULTY"),
                exclude_tags=("EXCLUDE-HARDCORE", "EXCLUDE-COMPETITIVE", "EXCLUDE-MMO"),
            ),
            _build_option(
                question_id=6,
                option_number=2,
                text=(
                    "Aproveitaria a oportunidade para iniciar uma experiência extensa, com progressão e objetivos de longo prazo."
                ),
                ctg_tags=("ROLE-PLAYING", "STRATEGY"),
                mod_tags=("PLANNING",),
                semantic_tags=("NARRATIVE", "PLANNING", "IMMERSION", "MANAGEMENT"),
                filter_tags=("LONG-PLAYTIME",),
            ),
            _build_option(
                question_id=6,
                option_number=3,
                text=(
                    "Exploraria diferentes possibilidades, sem estabelecer antecipadamente o que pretendo encontrar."
                ),
                ctg_tags=(),
                mod_tags=("DISCOVERY",),
                semantic_tags=("EXPLORATION", "DISCOVERY"),
                operational_flags=("NO-ADDITIONAL-PREFERENCE",),
            ),
            _build_option(
                question_id=6,
                option_number=4,
                text="Organizaria uma seleção de experiências para diferentes ocasiões futuras.",
                ctg_tags=(),
                mod_tags=("PLANNING",),
                semantic_tags=("PLANNING", "DISCOVERY"),
                operational_flags=("NO-ADDITIONAL-PREFERENCE",),
            ),
        ),
    ),
    QuestionData(
        question_id=7,
        prompt=(
            "Como você costuma reagir quando um jogo começa a ganhar bastante atenção na comunidade?"
        ),
        options=(
            _build_option(
                question_id=7,
                option_number=1,
                text="Fico curioso para experimentar aquilo que muitas pessoas estão comentando.",
                ctg_tags=(),
                mod_tags=("POPULARITY",),
                semantic_tags=(),
                filter_tags=("HIGH-PLAYER-COUNT",),
            ),
            _build_option(
                question_id=7,
                option_number=2,
                text="Não costumo mudar meus interesses em função da popularidade de um título.",
                ctg_tags=(),
                mod_tags=(),
                semantic_tags=(),
                operational_flags=("NO-POPULARITY-PREFERENCE",),
            ),
            _build_option(
                question_id=7,
                option_number=3,
                text=(
                    "Procuro saber se críticos, especialistas ou curadores que acompanho estão recomendando o jogo."
                ),
                ctg_tags=(),
                mod_tags=("EVALUATIONS",),
                semantic_tags=(),
                filter_tags=(
                    "HIGH-CRITICAL-ACCLAIM",
                    "CURATOR-APPROVED",
                    "TRUSTED-RECOMMENDATIONS",
                ),
            ),
            _build_option(
                question_id=7,
                option_number=4,
                text=(
                    "Tenho mais curiosidade por jogos que passam despercebidos ou são rejeitados pela maioria."
                ),
                ctg_tags=(),
                mod_tags=(),
                semantic_tags=("EXPERIMENTATION",),
                filter_tags=(
                    "LOW-POPULARITY",
                    "LOW-CRITICAL-ACCLAIM",
                    "NEUTRAL-REVIEWS",
                    "NEGATIVE-REVIEWS",
                    "VERY-NEGATIVE-REVIEWS",
                ),
            ),
        ),
    ),
    QuestionData(
        question_id=8,
        prompt="Qual situação seria mais frustrante a ponto de fazer você abandonar um jogo?",
        is_single_choice=True,
        options=(
            _build_option(
                question_id=8,
                option_number=1,
                text=(
                    "Descobrir que a experiência exige enfrentar outros jogadores constantemente para progredir ou competir."
                ),
                ctg_tags=(),
                mod_tags=(),
                semantic_tags=(),
                exclude_tags=("EXCLUDE-COMPETITIVE", "EXCLUDE-PVP"),
            ),
            _build_option(
                question_id=8,
                option_number=2,
                text=(
                    "Perceber que o jogo depende de longas sessões e de uma dedicação que não consigo manter."
                ),
                ctg_tags=(),
                mod_tags=(),
                semantic_tags=(),
                exclude_tags=("EXCLUDE-LONG-PLAYTIME", "EXCLUDE-HIGH-COMMITMENT"),
            ),
            _build_option(
                question_id=8,
                option_number=3,
                text=(
                    "Encontrar uma atmosfera baseada em horror, tensão psicológica ou desconforto persistente."
                ),
                ctg_tags=(),
                mod_tags=(),
                semantic_tags=(),
                exclude_tags=("EXCLUDE-HORROR", "EXCLUDE-HIGH-TENSION"),
            ),
            _build_option(
                question_id=8,
                option_number=4,
                text=(
                    "Sentir que a progressão é lenta demais e que pouco acontece durante as partidas."
                ),
                ctg_tags=(),
                mod_tags=(),
                semantic_tags=(),
                exclude_tags=("EXCLUDE-SLOW-PACED", "EXCLUDE-CONTEMPLATIVE"),
            ),
        ),
    ),
    QuestionData(
        question_id=9,
        prompt="Que tipo de descoberta você mais gostaria de encontrar em um jogo?",
        options=(
            _build_option(
                question_id=9,
                option_number=1,
                text=(
                    "Um título que esteja recebendo atenção de uma comunidade numerosa e participativa."
                ),
                ctg_tags=(),
                mod_tags=("POPULARITY", "MULTIPLAYER"),
                semantic_tags=("SOCIAL",),
                filter_tags=("HIGH-PLAYER-COUNT", "MULTIPLAYER"),
            ),
            _build_option(
                question_id=9,
                option_number=2,
                text=(
                    "Uma produção que demonstre consistência, receba avaliações positivas e continue sendo desenvolvida."
                ),
                ctg_tags=(),
                mod_tags=("EVALUATIONS",),
                semantic_tags=(),
                filter_tags=(
                    "ACTIVE-UPDATE",
                    "POSITIVE-REVIEWS",
                    "VERY-POSITIVE-REVIEWS",
                    "RECENT-REVIEWS",
                ),
            ),
            _build_option(
                question_id=9,
                option_number=3,
                text=(
                    "Uma experiência reconhecida por sua criatividade, direção artística e contribuição estética."
                ),
                ctg_tags=(),
                mod_tags=("EVALUATIONS",),
                semantic_tags=("CREATIVITY", "EXPERIMENTATION", "ATMOSPHERE"),
                filter_tags=("HIGH-CRITICAL-ACCLAIM",),
            ),
            _build_option(
                question_id=9,
                option_number=4,
                text=(
                    "Uma obra obscura, experimental ou pouco conhecida, que talvez não agrade à maioria das pessoas."
                ),
                ctg_tags=(),
                # Sem NEUTRAL/NEGATIVE/VERY-NEGATIVE-REVIEWS do PDF: "nicho" não quer dizer mal avaliado.
                mod_tags=(),
                semantic_tags=("EXPERIMENTATION", "CREATIVITY", "EXISTENTIALISM"),
                filter_tags=("LOW-POPULARITY", "LOW-REVIEW-VOLUME"),
            ),
        ),
    ),
    QuestionData(
        question_id=10,
        prompt=(
            "Ao consultar a página de um jogo na Steam, qual informação tende a pesar mais na sua decisão?"
        ),
        is_single_choice=True,
        options=(
            _build_option(
                question_id=10,
                option_number=1,
                text=(
                    "A recepção geral dos jogadores, especialmente quando predominam avaliações positivas."
                ),
                ctg_tags=(),
                mod_tags=("EVALUATIONS",),
                semantic_tags=(),
                filter_tags=("VERY-POSITIVE-REVIEWS", "POSITIVE-REVIEWS", "ALL-TIME-REVIEWS"),
            ),
            _build_option(
                question_id=10,
                option_number=2,
                text=(
                    "A consistência dos relatos, a credibilidade dos argumentos e a qualidade das análises."
                ),
                ctg_tags=(),
                mod_tags=("EVALUATIONS",),
                semantic_tags=(),
                filter_tags=("REVIEW-CREDIBILITY", "REVIEW-QUALITY", "ALL-TIME-REVIEWS"),
            ),
            _build_option(
                question_id=10,
                option_number=3,
                text="A opinião de curadores ou pessoas cujas preferências conheço e respeito.",
                ctg_tags=(),
                mod_tags=("EVALUATIONS",),
                semantic_tags=(),
                filter_tags=("CURATOR-APPROVED", "TRUSTED-RECOMMENDATIONS"),
            ),
            _build_option(
                question_id=10,
                option_number=4,
                text="Nenhuma dessas informações é particularmente decisiva para mim.",
                ctg_tags=(),
                mod_tags=(),
                semantic_tags=(),
                operational_flags=("NO-REVIEW-PREFERENCE",),
            ),
        ),
    ),
    QuestionData(
        question_id=11,
        prompt="Qual destas afirmações melhor representa sua relação com o catálogo pago da Steam?",
        is_single_choice=True,
        options=(
            _build_option(
                question_id=11,
                option_number=1,
                text=(
                    "Tenho interesse principalmente em jogos gratuitos, sem disposição atual para comprar títulos."
                ),
                ctg_tags=(),
                mod_tags=(),
                semantic_tags=(),
                filter_tags=("FREE-TO-PLAY", "FREE-TO-PLAY-ONLY"),
            ),
            _build_option(
                question_id=11,
                option_number=2,
                text=(
                    "Posso comprar um jogo quando sua qualidade e seu custo-benefício parecem suficientemente convincentes."
                ),
                ctg_tags=(),
                mod_tags=("EVALUATIONS",),
                semantic_tags=(),
                filter_tags=(
                    "POSITIVE-REVIEWS",
                    "VERY-POSITIVE-REVIEWS",
                    "HIGH-REVIEW-SCORE",
                    "HIGH-VALUE",
                ),
            ),
            _build_option(
                question_id=11,
                option_number=3,
                text=(
                    "Não estabeleço uma relação específica entre preço e interesse: ambos dependem do jogo."
                ),
                ctg_tags=(),
                mod_tags=(),
                semantic_tags=(),
                operational_flags=("NO-PRICE-PREFERENCE",),
            ),
            _build_option(
                question_id=11,
                option_number=4,
                text=(
                    "Estou disposto a pagar por uma experiência que corresponda exatamente ao que procuro."
                ),
                ctg_tags=(),
                mod_tags=(),
                semantic_tags=(),
                operational_flags=("NO-PRICE-RESTRICTION",),
            ),
        ),
    ),
    QuestionData(
        question_id=12,
        prompt="Qual tipo de recomendação teria maior valor para você neste momento?",
        options=(
            _build_option(
                question_id=12,
                option_number=1,
                text=(
                    "Algo que exija concentração, precisão e evolução constante das minhas capacidades."
                ),
                ctg_tags=(),
                mod_tags=("DIFFICULTY",),
                semantic_tags=("MASTERY", "CHALLENGE", "PRECISION"),
            ),
            _build_option(
                question_id=12,
                option_number=2,
                text=(
                    "Algo fora do meu repertório habitual, capaz de apresentar uma proposta realmente inesperada."
                ),
                ctg_tags=(),
                mod_tags=("DISCOVERY",),
                semantic_tags=("DISCOVERY", "EXPERIMENTATION"),
                filter_tags=("LOW-POPULARITY",),
                operational_flags=("DIVERSIFY-RECOMMENDATIONS",),
            ),
            _build_option(
                question_id=12,
                option_number=3,
                text=(
                    "Algo que proporcione experiências compartilhadas, seja por cooperação ou interação social."
                ),
                ctg_tags=(),
                mod_tags=("MULTIPLAYER",),
                semantic_tags=("SOCIAL", "COOPERATION"),
                filter_tags=("MULTIPLAYER",),
            ),
            _build_option(
                question_id=12,
                option_number=4,
                text="Algo simples, acessível e agradável, que não exija muita energia mental.",
                ctg_tags=(),
                mod_tags=("RELAXATION",),
                semantic_tags=("TRANQUILITY", "ACCESSIBILITY"),
                filter_tags=("LOW-COMMITMENT", "LOW-DIFFICULTY", "SHORT-PLAYTIME"),
            ),
        ),
    ),
)


# Questionário 3 (casos/caso3/Novos Questionários.pdf)
_QUESTIONS_3: Tuple[QuestionData, ...] = (
    QuestionData(
        question_id=1,
        prompt="Qual destas situações seria mais interessante de vivenciar em um jogo?",
        options=(
            _build_option(
                question_id=1,
                option_number=1,
                text=(
                    "Participar de um universo fantástico, com grandes conflitos, desafios e possibilidades de superação."
                ),
                ctg_tags=("ROLE-PLAYING",),
                mod_tags=("DIFFICULTY",),
                semantic_tags=("CHALLENGE", "POWER"),
            ),
            _build_option(
                question_id=1,
                option_number=2,
                text=(
                    "Desvendar acontecimentos que parecem não fazer sentido, conectando pistas e interpretações."
                ),
                ctg_tags=(),
                mod_tags=("ATMOSPHERE",),
                semantic_tags=(
                    "MYSTERY",
                    "INVESTIGATION",
                    "ATMOSPHERE",
                    "IMMERSION",
                    "EXPLORATION",
                ),
            ),
            _build_option(
                question_id=1,
                option_number=3,
                text="Participar de acontecimentos absurdos, inesperados e frequentemente cômicos.",
                ctg_tags=(),
                mod_tags=("FUNNY",),
                semantic_tags=("HUMOR", "PLAYFULNESS", "CHAOS", "ACCESSIBILITY"),
            ),
            _build_option(
                question_id=1,
                option_number=4,
                text=(
                    "Conhecer um ambiente sereno, no qual a experiência esteja mais relacionada à apreciação do que à conquista."
                ),
                ctg_tags=(),
                mod_tags=("RELAXATION",),
                semantic_tags=("TRANQUILITY", "COZY", "CONTEMPLATION"),
            ),
        ),
    ),
    QuestionData(
        question_id=2,
        prompt=(
            "Imagine que você encontrou um jogo que parece ter sido feito sob medida para seus interesses. O que faria depois de terminá-lo?"
        ),
        options=(
            _build_option(
                question_id=2,
                option_number=1,
                text=(
                    "Tentaria encontrar outros caminhos e possibilidades dentro daquela mesma experiência."
                ),
                ctg_tags=(),
                mod_tags=("REPLAYABILITY",),
                semantic_tags=("EXPLORATION", "DISCOVERY"),
            ),
            _build_option(
                question_id=2,
                option_number=2,
                text="Procuraria imediatamente outro título que oferecesse sensações semelhantes.",
                ctg_tags=(),
                mod_tags=(),
                semantic_tags=(),
                operational_flags=("PRESERVE-PREVIOUS-PREFERENCES",),
            ),
            _build_option(
                question_id=2,
                option_number=3,
                text=(
                    "Aproveitaria a oportunidade para experimentar um gênero ou uma proposta que nunca considerei antes."
                ),
                ctg_tags=(),
                mod_tags=(),
                semantic_tags=("EXPERIMENTATION", "DISCOVERY"),
                operational_flags=("DIVERSIFY-RECOMMENDATIONS", "REDUCE-PREVIOUS-PREFERENCES"),
            ),
            _build_option(
                question_id=2,
                option_number=4,
                text=(
                    "Consideraria aquela experiência suficiente por enquanto e daria um intervalo antes de jogar novamente."
                ),
                ctg_tags=(),
                mod_tags=(),
                semantic_tags=("CONTEMPLATION", "NARRATIVE", "EXISTENTIALISM"),
            ),
        ),
    ),
    QuestionData(
        question_id=3,
        prompt="Qual destas formas de aproveitar um jogo combina mais com sua rotina?",
        options=(
            _build_option(
                question_id=3,
                option_number=1,
                text=(
                    "Quero conseguir aproveitar uma experiência mesmo quando tenho apenas alguns minutos disponíveis."
                ),
                ctg_tags=(),
                mod_tags=("FAST-PACE",),
                semantic_tags=(),
                filter_tags=("LOW-COMMITMENT", "SHORT-PLAYTIME", "FREE-TO-PLAY", "LOW-DIFFICULTY"),
                exclude_tags=("EXCLUDE-HARDCORE", "EXCLUDE-COMPETITIVE", "EXCLUDE-MMO"),
            ),
            _build_option(
                question_id=3,
                option_number=2,
                text=(
                    "Prefiro experiências que possam ocupar uma parte significativa do meu tempo, com objetivos que se desenvolvam gradualmente."
                ),
                ctg_tags=("ROLE-PLAYING", "STRATEGY"),
                mod_tags=("PLANNING",),
                semantic_tags=("NARRATIVE", "PLANNING", "IMMERSION", "MANAGEMENT"),
                filter_tags=("LONG-PLAYTIME",),
            ),
            _build_option(
                question_id=3,
                option_number=3,
                text=(
                    "Não tenho uma rotina específica: gosto de encontrar jogos conforme minha disposição."
                ),
                ctg_tags=(),
                mod_tags=("DISCOVERY",),
                semantic_tags=("EXPLORATION", "DISCOVERY"),
                operational_flags=("NO-ADDITIONAL-PREFERENCE",),
            ),
            _build_option(
                question_id=3,
                option_number=4,
                text=(
                    "Gosto de manter diferentes experiências disponíveis para escolher conforme a ocasião."
                ),
                ctg_tags=(),
                mod_tags=("PLANNING",),
                semantic_tags=("PLANNING", "DISCOVERY"),
                operational_flags=("NO-ADDITIONAL-PREFERENCE",),
            ),
        ),
    ),
    QuestionData(
        question_id=4,
        prompt=(
            "Qual destas atividades mais provavelmente faria você esquecer o tempo enquanto joga?"
        ),
        is_single_choice=True,
        options=(
            _build_option(
                question_id=4,
                option_number=1,
                text=(
                    "Construir uma relação com personagens e acompanhar as consequências de suas decisões."
                ),
                ctg_tags=("ROLE-PLAYING",),
                mod_tags=("NARRATIVE",),
                semantic_tags=("NARRATIVE", "LORE", "EMOTION", "IMMERSION"),
            ),
            _build_option(
                question_id=4,
                option_number=2,
                text=(
                    "Aprender sistemas complexos, aperfeiçoar técnicas e descobrir novas formas de jogar."
                ),
                ctg_tags=(),
                mod_tags=("DIFFICULTY",),
                semantic_tags=("MASTERY", "CHALLENGE"),
            ),
            _build_option(
                question_id=4,
                option_number=3,
                text=(
                    "Percorrer ambientes desconhecidos, encontrar lugares secretos e compreender a história daquele mundo."
                ),
                ctg_tags=(),
                mod_tags=("DISCOVERY",),
                semantic_tags=("EXPLORATION", "DISCOVERY", "LORE", "IMMERSION"),
                filter_tags=("OPEN-WORLD",),
            ),
            _build_option(
                question_id=4,
                option_number=4,
                text=(
                    "Participar de acontecimentos coletivos, interagir e construir experiências com outros jogadores."
                ),
                ctg_tags=(),
                mod_tags=("MULTIPLAYER",),
                semantic_tags=("SOCIAL", "COOPERATION"),
                filter_tags=("MULTIPLAYER",),
            ),
        ),
    ),
    QuestionData(
        question_id=5,
        prompt="Se você pudesse escolher o ambiente de uma experiência para hoje, qual seria?",
        options=(
            _build_option(
                question_id=5,
                option_number=1,
                text=(
                    "Um ambiente movimentado, com possibilidades de ação, cooperação e acontecimentos imprevisíveis."
                ),
                ctg_tags=("ACTION-ADVENTURE",),
                mod_tags=("MULTIPLAYER",),
                semantic_tags=("PLAYFULNESS", "SOCIAL", "COOPERATION"),
                filter_tags=("MULTIPLAYER",),
            ),
            _build_option(
                question_id=5,
                option_number=2,
                text=(
                    "Uma situação de confronto, em que cada decisão possa representar uma oportunidade de vitória ou derrota."
                ),
                ctg_tags=("COMBAT-FIGHTING", "SHOOTER"),
                mod_tags=("COMPETITION", "INTENSITY"),
                semantic_tags=("COMPETITION", "CHALLENGE", "MASTERY", "ADRENALINE"),
            ),
            _build_option(
                question_id=5,
                option_number=3,
                text=(
                    "Um universo narrativo complexo, que permita experimentar emoções e refletir sobre questões existenciais."
                ),
                ctg_tags=("ROLE-PLAYING",),
                mod_tags=("NARRATIVE", "ATMOSPHERE"),
                semantic_tags=("EMOTION", "NARRATIVE", "ATMOSPHERE", "IMMERSION", "EXISTENTIALISM"),
            ),
            _build_option(
                question_id=5,
                option_number=4,
                text=(
                    "Um espaço agradável, onde possa desenvolver atividades sem pressão e aproveitar o próprio ritmo."
                ),
                ctg_tags=(),
                mod_tags=("RELAXATION",),
                semantic_tags=("TRANQUILITY", "COZY", "CONTEMPLATION", "ACCESSIBILITY"),
                filter_tags=("LOW-DIFFICULTY",),
            ),
        ),
    ),
    QuestionData(
        question_id=6,
        prompt="O que mais provavelmente faria você perder o interesse por uma experiência?",
        is_single_choice=True,
        options=(
            _build_option(
                question_id=6,
                option_number=1,
                text=(
                    "A obrigação de disputar constantemente contra outras pessoas para conseguir aproveitar o jogo."
                ),
                ctg_tags=(),
                mod_tags=(),
                semantic_tags=(),
                exclude_tags=("EXCLUDE-COMPETITIVE", "EXCLUDE-PVP"),
            ),
            _build_option(
                question_id=6,
                option_number=2,
                text=(
                    "A necessidade de investir uma quantidade excessiva de horas para alcançar objetivos satisfatórios."
                ),
                ctg_tags=(),
                mod_tags=(),
                semantic_tags=(),
                exclude_tags=("EXCLUDE-LONG-PLAYTIME", "EXCLUDE-HIGH-COMMITMENT"),
            ),
            _build_option(
                question_id=6,
                option_number=3,
                text=(
                    "A presença contínua de situações assustadoras, opressivas ou psicologicamente desconfortáveis."
                ),
                ctg_tags=(),
                mod_tags=(),
                semantic_tags=(),
                exclude_tags=("EXCLUDE-HORROR", "EXCLUDE-HIGH-TENSION"),
            ),
            _build_option(
                question_id=6,
                option_number=4,
                text="Uma progressão excessivamente lenta, com longos períodos de pouca atividade.",
                ctg_tags=(),
                mod_tags=(),
                semantic_tags=(),
                exclude_tags=("EXCLUDE-SLOW-PACED", "EXCLUDE-CONTEMPLATIVE"),
            ),
        ),
    ),
    QuestionData(
        question_id=7,
        prompt=(
            "Qual destas descobertas seria mais interessante encontrar enquanto procura seu próximo jogo?"
        ),
        options=(
            _build_option(
                question_id=7,
                option_number=1,
                text=(
                    "Uma produção muito popular, com uma comunidade expressiva e bastante atividade online."
                ),
                ctg_tags=(),
                mod_tags=("POPULARITY", "MULTIPLAYER"),
                semantic_tags=("SOCIAL",),
                filter_tags=("HIGH-PLAYER-COUNT", "MULTIPLAYER"),
            ),
            _build_option(
                question_id=7,
                option_number=2,
                text=(
                    "Um título que demonstre estabilidade, boas avaliações e continuidade no desenvolvimento."
                ),
                ctg_tags=(),
                mod_tags=("EVALUATIONS",),
                semantic_tags=(),
                filter_tags=(
                    "ACTIVE-UPDATE",
                    "POSITIVE-REVIEWS",
                    "VERY-POSITIVE-REVIEWS",
                    "RECENT-REVIEWS",
                ),
            ),
            _build_option(
                question_id=7,
                option_number=3,
                text=(
                    "Uma obra reconhecida por sua originalidade, qualidade artística e relevância crítica."
                ),
                ctg_tags=(),
                mod_tags=("EVALUATIONS",),
                semantic_tags=("CREATIVITY", "EXPERIMENTATION", "ATMOSPHERE"),
                filter_tags=("HIGH-CRITICAL-ACCLAIM",),
            ),
            _build_option(
                question_id=7,
                option_number=4,
                text=(
                    "Uma experiência pouco conhecida, que apresente uma identidade experimental ou controversa."
                ),
                ctg_tags=(),
                # Sem NEUTRAL/NEGATIVE/VERY-NEGATIVE-REVIEWS do PDF: "nicho" não quer dizer mal avaliado.
                mod_tags=(),
                semantic_tags=("EXPERIMENTATION", "CREATIVITY", "EXISTENTIALISM"),
                filter_tags=("LOW-POPULARITY", "LOW-REVIEW-VOLUME"),
            ),
        ),
    ),
    QuestionData(
        question_id=8,
        prompt=(
            "Quando você percebe que está fazendo pouco progresso, qual pensamento mais se aproxima da sua reação?"
        ),
        options=(
            _build_option(
                question_id=8,
                option_number=1,
                text=(
                    "Ainda não encontrei a estratégia certa. Vou continuar tentando até conseguir."
                ),
                ctg_tags=(),
                mod_tags=("DIFFICULTY",),
                semantic_tags=("MASTERY", "CHALLENGE"),
            ),
            _build_option(
                question_id=8,
                option_number=2,
                text=(
                    "Provavelmente existe alguma possibilidade que ainda não considerei. Preciso investigar melhor."
                ),
                ctg_tags=(),
                mod_tags=("DISCOVERY",),
                semantic_tags=("EXPLORATION", "DISCOVERY", "EXPERIMENTATION"),
            ),
            _build_option(
                question_id=8,
                option_number=3,
                text=(
                    "Não preciso transformar tudo em uma obrigação. Posso aproveitar a situação de outra maneira."
                ),
                ctg_tags=(),
                mod_tags=("FUNNY",),
                semantic_tags=("HUMOR", "PLAYFULNESS", "CHAOS"),
            ),
            _build_option(
                question_id=8,
                option_number=4,
                text=(
                    "Prefiro utilizar os recursos disponíveis para tornar o progresso mais acessível."
                ),
                ctg_tags=(),
                mod_tags=("ACCESSIBILITY",),
                semantic_tags=("COOPERATION", "ACCESSIBILITY"),
                filter_tags=("LOW-DIFFICULTY",),
            ),
        ),
    ),
    QuestionData(
        question_id=9,
        prompt=(
            "Como você costuma reagir quando descobre que um jogo muito comentado não recebeu boas avaliações?"
        ),
        is_single_choice=True,
        options=(
            _build_option(
                question_id=9,
                option_number=1,
                text=(
                    "Ainda tenho vontade de experimentar, especialmente se houver bastante gente jogando."
                ),
                ctg_tags=(),
                mod_tags=("POPULARITY",),
                semantic_tags=(),
                filter_tags=("HIGH-PLAYER-COUNT",),
            ),
            _build_option(
                question_id=9,
                option_number=2,
                text="Não considero a popularidade ou a recepção pública fatores determinantes.",
                ctg_tags=(),
                mod_tags=(),
                semantic_tags=(),
                operational_flags=("NO-POPULARITY-PREFERENCE",),
            ),
            _build_option(
                question_id=9,
                option_number=3,
                text=(
                    "Procuro avaliações de críticos e curadores que tenham critérios semelhantes aos meus."
                ),
                ctg_tags=(),
                mod_tags=("EVALUATIONS",),
                semantic_tags=(),
                filter_tags=(
                    "HIGH-CRITICAL-ACCLAIM",
                    "CURATOR-APPROVED",
                    "TRUSTED-RECOMMENDATIONS",
                ),
            ),
            _build_option(
                question_id=9,
                option_number=4,
                text=(
                    "A recepção negativa pode até aumentar minha curiosidade sobre o que torna aquele jogo diferente."
                ),
                ctg_tags=(),
                mod_tags=(),
                semantic_tags=("EXPERIMENTATION",),
                filter_tags=(
                    "LOW-POPULARITY",
                    "LOW-CRITICAL-ACCLAIM",
                    "NEUTRAL-REVIEWS",
                    "NEGATIVE-REVIEWS",
                    "VERY-NEGATIVE-REVIEWS",
                ),
            ),
        ),
    ),
    QuestionData(
        question_id=10,
        prompt=(
            "Qual seria sua postura diante de uma avaliação negativa publicada por outro jogador?"
        ),
        is_single_choice=True,
        options=(
            _build_option(
                question_id=10,
                option_number=1,
                text=(
                    "Daria preferência a títulos com uma recepção geral predominantemente positiva."
                ),
                ctg_tags=(),
                mod_tags=("EVALUATIONS",),
                semantic_tags=(),
                filter_tags=("VERY-POSITIVE-REVIEWS", "POSITIVE-REVIEWS", "ALL-TIME-REVIEWS"),
            ),
            _build_option(
                question_id=10,
                option_number=2,
                text=(
                    "Procuraria compreender se a crítica apresenta argumentos consistentes e experiências verificáveis."
                ),
                ctg_tags=(),
                mod_tags=("EVALUATIONS",),
                semantic_tags=(),
                filter_tags=("REVIEW-CREDIBILITY", "REVIEW-QUALITY", "ALL-TIME-REVIEWS"),
            ),
            _build_option(
                question_id=10,
                option_number=3,
                text=(
                    "Consideraria mais relevantes as opiniões de pessoas ou curadores em quem confio."
                ),
                ctg_tags=(),
                mod_tags=("EVALUATIONS",),
                semantic_tags=(),
                filter_tags=("CURATOR-APPROVED", "TRUSTED-RECOMMENDATIONS"),
            ),
            _build_option(
                question_id=10,
                option_number=4,
                text="Não permitiria que uma avaliação isolada determinasse minha decisão.",
                ctg_tags=(),
                mod_tags=(),
                semantic_tags=(),
                operational_flags=("NO-REVIEW-PREFERENCE",),
            ),
        ),
    ),
    QuestionData(
        question_id=11,
        prompt=(
            "Qual destas condições melhor representa sua disposição financeira para experimentar jogos?"
        ),
        options=(
            _build_option(
                question_id=11,
                option_number=1,
                text=(
                    "Só considero uma compra quando há boas indicações de qualidade e valor pelo dinheiro."
                ),
                ctg_tags=(),
                mod_tags=("EVALUATIONS",),
                semantic_tags=(),
                filter_tags=(
                    "POSITIVE-REVIEWS",
                    "VERY-POSITIVE-REVIEWS",
                    "HIGH-REVIEW-SCORE",
                    "HIGH-VALUE",
                ),
            ),
            _build_option(
                question_id=11,
                option_number=2,
                text="Prefiro manter minhas escolhas restritas a jogos gratuitos ou free-to-play.",
                ctg_tags=(),
                mod_tags=(),
                semantic_tags=(),
                filter_tags=("FREE-TO-PLAY", "FREE-TO-PLAY-ONLY"),
            ),
            _build_option(
                question_id=11,
                option_number=3,
                text="Não tenho uma restrição específica relacionada ao preço.",
                ctg_tags=(),
                mod_tags=(),
                semantic_tags=(),
                operational_flags=("NO-PRICE-PREFERENCE",),
            ),
            _build_option(
                question_id=11,
                option_number=4,
                text=(
                    "Estou disposto a investir em jogos que correspondam às minhas expectativas, independentemente do preço."
                ),
                ctg_tags=(),
                mod_tags=(),
                semantic_tags=(),
                operational_flags=("NO-PRICE-RESTRICTION",),
            ),
        ),
    ),
    QuestionData(
        question_id=12,
        prompt=(
            "Se você pudesse receber uma recomendação completamente inesperada, o que gostaria que ela proporcionasse?"
        ),
        options=(
            _build_option(
                question_id=12,
                option_number=1,
                text=(
                    "Uma oportunidade de testar minhas capacidades em situações que exijam precisão e persistência."
                ),
                ctg_tags=(),
                mod_tags=("DIFFICULTY",),
                semantic_tags=("MASTERY", "CHALLENGE", "PRECISION"),
            ),
            _build_option(
                question_id=12,
                option_number=2,
                text=(
                    "O contato com uma proposta criativa que amplie meu repertório e contrarie minhas expectativas habituais."
                ),
                ctg_tags=(),
                mod_tags=("DISCOVERY",),
                semantic_tags=("DISCOVERY", "EXPERIMENTATION"),
                filter_tags=("LOW-POPULARITY",),
                operational_flags=("DIVERSIFY-RECOMMENDATIONS",),
            ),
            _build_option(
                question_id=12,
                option_number=3,
                text=(
                    "A possibilidade de compartilhar uma experiência significativa com outras pessoas."
                ),
                ctg_tags=(),
                mod_tags=("MULTIPLAYER",),
                semantic_tags=("SOCIAL", "COOPERATION"),
                filter_tags=("MULTIPLAYER",),
            ),
            _build_option(
                question_id=12,
                option_number=4,
                text=(
                    "Uma forma agradável de ocupar meu tempo, sem precisar de grandes esforços ou compromissos."
                ),
                ctg_tags=(),
                mod_tags=("RELAXATION",),
                semantic_tags=("TRANQUILITY", "ACCESSIBILITY"),
                filter_tags=("LOW-COMMITMENT", "LOW-DIFFICULTY", "SHORT-PLAYTIME"),
            ),
        ),
    ),
)


# Questionário 4 (casos/caso3/Novos Questionários.pdf)
_QUESTIONS_4: Tuple[QuestionData, ...] = (
    QuestionData(
        question_id=1,
        prompt="O que faz você sentir que vale a pena investir mais algumas horas em um jogo?",
        options=(
            _build_option(
                question_id=1,
                option_number=1,
                text=(
                    "A sensação de participar de uma história que continua se desenvolvendo e revelando novos significados."
                ),
                ctg_tags=("ROLE-PLAYING",),
                mod_tags=("NARRATIVE",),
                semantic_tags=("NARRATIVE", "LORE", "EMOTION", "IMMERSION"),
            ),
            _build_option(
                question_id=1,
                option_number=2,
                text=(
                    "A existência de sistemas complexos, nos quais sempre há alguma habilidade para aperfeiçoar."
                ),
                ctg_tags=(),
                mod_tags=("DIFFICULTY",),
                semantic_tags=("MASTERY", "CHALLENGE"),
            ),
            _build_option(
                question_id=1,
                option_number=3,
                text=(
                    "A impressão de que ainda existe uma enorme quantidade de coisas desconhecidas para descobrir."
                ),
                ctg_tags=(),
                mod_tags=("DISCOVERY",),
                semantic_tags=("EXPLORATION", "DISCOVERY", "LORE", "IMMERSION"),
                filter_tags=("OPEN-WORLD",),
            ),
            _build_option(
                question_id=1,
                option_number=4,
                text=(
                    "A possibilidade de construir relações, colaborar e produzir acontecimentos com outros jogadores."
                ),
                ctg_tags=(),
                mod_tags=("MULTIPLAYER",),
                semantic_tags=("SOCIAL", "COOPERATION"),
                filter_tags=("MULTIPLAYER",),
            ),
        ),
    ),
    QuestionData(
        question_id=2,
        prompt=(
            "Se você pudesse escolher uma experiência para acompanhar seu estado de espírito hoje, qual seria?"
        ),
        options=(
            _build_option(
                question_id=2,
                option_number=1,
                text=(
                    "Uma aventura descontraída, na qual a diversão venha também da interação com outras pessoas."
                ),
                ctg_tags=("ACTION-ADVENTURE",),
                mod_tags=("MULTIPLAYER",),
                semantic_tags=("PLAYFULNESS", "SOCIAL", "COOPERATION"),
                filter_tags=("MULTIPLAYER",),
            ),
            _build_option(
                question_id=2,
                option_number=2,
                text=(
                    "Uma experiência intensa, com situações de risco, confrontos e decisões que exijam concentração."
                ),
                ctg_tags=("COMBAT-FIGHTING", "SHOOTER"),
                mod_tags=("COMPETITION", "INTENSITY"),
                semantic_tags=("COMPETITION", "CHALLENGE", "MASTERY", "ADRENALINE"),
            ),
            _build_option(
                question_id=2,
                option_number=3,
                text=(
                    "Uma jornada de caráter introspectivo, na qual a ambientação e os acontecimentos tenham profundidade emocional."
                ),
                ctg_tags=("ROLE-PLAYING",),
                mod_tags=("NARRATIVE", "ATMOSPHERE"),
                semantic_tags=("EMOTION", "NARRATIVE", "ATMOSPHERE", "IMMERSION", "EXISTENTIALISM"),
            ),
            _build_option(
                question_id=2,
                option_number=4,
                text=(
                    "Uma atividade tranquila, sem exigência de desempenho ou necessidade de enfrentar desafios constantes."
                ),
                ctg_tags=(),
                mod_tags=("RELAXATION",),
                semantic_tags=("TRANQUILITY", "COZY", "CONTEMPLATION", "ACCESSIBILITY"),
                filter_tags=("LOW-DIFFICULTY",),
            ),
        ),
    ),
    QuestionData(
        question_id=3,
        prompt=(
            "Quando uma situação parece impossível de resolver, qual costuma ser sua primeira reação?"
        ),
        options=(
            _build_option(
                question_id=3,
                option_number=1,
                text=(
                    "Aceitar o desafio e tentar repetidamente, mesmo que seja necessário mudar minha abordagem várias vezes."
                ),
                ctg_tags=(),
                mod_tags=("DIFFICULTY",),
                semantic_tags=("MASTERY", "CHALLENGE"),
            ),
            _build_option(
                question_id=3,
                option_number=2,
                text=(
                    "Procurar informações, observar detalhes e investigar possibilidades que ainda não foram consideradas."
                ),
                ctg_tags=(),
                mod_tags=("DISCOVERY",),
                semantic_tags=("EXPLORATION", "DISCOVERY", "EXPERIMENTATION"),
            ),
            _build_option(
                question_id=3,
                option_number=3,
                text=(
                    "Experimentar soluções improvisadas e aproveitar o que acontecer, mesmo que tudo dê errado."
                ),
                ctg_tags=(),
                mod_tags=("FUNNY",),
                semantic_tags=("HUMOR", "PLAYFULNESS", "CHAOS"),
            ),
            _build_option(
                question_id=3,
                option_number=4,
                text=(
                    "Procurar alternativas que permitam continuar sem transformar o obstáculo em uma fonte de frustração."
                ),
                ctg_tags=(),
                mod_tags=("ACCESSIBILITY",),
                semantic_tags=("COOPERATION", "ACCESSIBILITY"),
                filter_tags=("LOW-DIFFICULTY",),
            ),
        ),
    ),
    QuestionData(
        question_id=4,
        prompt="Qual destas situações mais representa sua maneira de descobrir novos jogos?",
        is_single_choice=True,
        options=(
            _build_option(
                question_id=4,
                option_number=1,
                text=(
                    "Acompanhar lançamentos que estão movimentando grandes comunidades e despertando interesse coletivo."
                ),
                ctg_tags=(),
                mod_tags=("POPULARITY",),
                semantic_tags=(),
                filter_tags=("HIGH-PLAYER-COUNT",),
            ),
            _build_option(
                question_id=4,
                option_number=2,
                text="Encontrar títulos independentemente de sua popularidade ou repercussão.",
                ctg_tags=(),
                mod_tags=(),
                semantic_tags=(),
                operational_flags=("NO-POPULARITY-PREFERENCE",),
            ),
            _build_option(
                question_id=4,
                option_number=3,
                text=(
                    "Conhecer jogos por meio de análises especializadas, curadorias e recomendações de pessoas que acompanho."
                ),
                ctg_tags=(),
                mod_tags=("EVALUATIONS",),
                semantic_tags=(),
                filter_tags=(
                    "HIGH-CRITICAL-ACCLAIM",
                    "CURATOR-APPROVED",
                    "TRUSTED-RECOMMENDATIONS",
                ),
            ),
            _build_option(
                question_id=4,
                option_number=4,
                text=(
                    "Investigar jogos desconhecidos, esquecidos ou que tenham recebido pouca atenção e reconhecimento."
                ),
                ctg_tags=(),
                mod_tags=(),
                semantic_tags=("EXPERIMENTATION",),
                filter_tags=(
                    "LOW-POPULARITY",
                    "LOW-CRITICAL-ACCLAIM",
                    "NEUTRAL-REVIEWS",
                    "NEGATIVE-REVIEWS",
                    "VERY-NEGATIVE-REVIEWS",
                ),
            ),
        ),
    ),
    QuestionData(
        question_id=5,
        prompt=(
            "Qual destes elementos visuais e atmosféricos mais despertaria sua vontade de conhecer um jogo?"
        ),
        options=(
            _build_option(
                question_id=5,
                option_number=1,
                text=(
                    "Um mundo grandioso, com desafios imponentes e uma sensação constante de superação."
                ),
                ctg_tags=("ROLE-PLAYING",),
                mod_tags=("DIFFICULTY",),
                semantic_tags=("CHALLENGE", "POWER"),
            ),
            _build_option(
                question_id=5,
                option_number=2,
                text=(
                    "Uma ambientação enigmática, na qual o desconhecido seja tão importante quanto aquilo que está visível."
                ),
                ctg_tags=(),
                mod_tags=("ATMOSPHERE",),
                semantic_tags=(
                    "MYSTERY",
                    "INVESTIGATION",
                    "ATMOSPHERE",
                    "IMMERSION",
                    "EXPLORATION",
                ),
            ),
            _build_option(
                question_id=5,
                option_number=3,
                text=(
                    "Uma estética extravagante, acompanhada de situações cômicas e acontecimentos imprevisíveis."
                ),
                ctg_tags=(),
                mod_tags=("FUNNY",),
                semantic_tags=("HUMOR", "PLAYFULNESS", "CHAOS", "ACCESSIBILITY"),
            ),
            _build_option(
                question_id=5,
                option_number=4,
                text=(
                    "Um universo visualmente acolhedor, com paisagens agradáveis e uma atmosfera contemplativa."
                ),
                ctg_tags=(),
                mod_tags=("RELAXATION",),
                semantic_tags=("TRANQUILITY", "COZY", "CONTEMPLATION"),
            ),
        ),
    ),
    QuestionData(
        question_id=6,
        prompt=(
            "O que você costuma fazer quando sente que já aproveitou tudo o que um jogo tinha a oferecer?"
        ),
        options=(
            _build_option(
                question_id=6,
                option_number=1,
                text=(
                    "Continuo explorando, procurando conteúdos escondidos ou maneiras diferentes de experimentar a mesma obra."
                ),
                ctg_tags=(),
                mod_tags=("REPLAYABILITY",),
                semantic_tags=("EXPLORATION", "DISCOVERY"),
            ),
            _build_option(
                question_id=6,
                option_number=2,
                text=(
                    "Procuro outro jogo que mantenha os elementos que tornaram aquela experiência especial."
                ),
                ctg_tags=(),
                mod_tags=(),
                semantic_tags=(),
                operational_flags=("PRESERVE-PREVIOUS-PREFERENCES",),
            ),
            _build_option(
                question_id=6,
                option_number=3,
                text=(
                    "Mudo completamente de direção e procuro algo que não tenha relação com minha experiência anterior."
                ),
                ctg_tags=(),
                mod_tags=(),
                semantic_tags=("EXPERIMENTATION", "DISCOVERY"),
                operational_flags=("DIVERSIFY-RECOMMENDATIONS", "REDUCE-PREVIOUS-PREFERENCES"),
            ),
            _build_option(
                question_id=6,
                option_number=4,
                text=(
                    "Encerro minha busca por novas experiências e aproveito o intervalo sem jogos."
                ),
                ctg_tags=(),
                mod_tags=(),
                semantic_tags=("CONTEMPLATION", "NARRATIVE", "EXISTENTIALISM"),
            ),
        ),
    ),
    QuestionData(
        question_id=7,
        prompt=(
            "Se você tivesse que montar uma pequena biblioteca de jogos para conhecer nos próximos meses, qual critério utilizaria?"
        ),
        options=(
            _build_option(
                question_id=7,
                option_number=1,
                text=(
                    "Escolheria títulos com comunidades expressivas, que oferecessem oportunidades de interação e participação coletiva."
                ),
                ctg_tags=(),
                mod_tags=("POPULARITY", "MULTIPLAYER"),
                semantic_tags=("SOCIAL",),
                filter_tags=("HIGH-PLAYER-COUNT", "MULTIPLAYER"),
            ),
            _build_option(
                question_id=7,
                option_number=2,
                text=(
                    "Daria preferência a jogos consolidados, bem avaliados e que continuassem recebendo suporte."
                ),
                ctg_tags=(),
                mod_tags=("EVALUATIONS",),
                semantic_tags=(),
                filter_tags=(
                    "ACTIVE-UPDATE",
                    "POSITIVE-REVIEWS",
                    "VERY-POSITIVE-REVIEWS",
                    "RECENT-REVIEWS",
                ),
            ),
            _build_option(
                question_id=7,
                option_number=3,
                text=(
                    "Procuraria obras reconhecidas por sua qualidade artística, originalidade e experimentação."
                ),
                ctg_tags=(),
                mod_tags=("EVALUATIONS",),
                semantic_tags=("CREATIVITY", "EXPERIMENTATION", "ATMOSPHERE"),
                filter_tags=("HIGH-CRITICAL-ACCLAIM",),
            ),
            _build_option(
                question_id=7,
                option_number=4,
                text=(
                    "Montaria uma seleção de experiências alternativas, obscuras ou pouco convencionais."
                ),
                ctg_tags=(),
                # Sem NEUTRAL/NEGATIVE/VERY-NEGATIVE-REVIEWS do PDF: "nicho" não quer dizer mal avaliado.
                mod_tags=(),
                semantic_tags=("EXPERIMENTATION", "CREATIVITY", "EXISTENTIALISM"),
                filter_tags=("LOW-POPULARITY", "LOW-REVIEW-VOLUME"),
            ),
        ),
    ),
    QuestionData(
        question_id=8,
        prompt="Como você gostaria que um jogo se encaixasse na sua vida cotidiana?",
        options=(
            _build_option(
                question_id=8,
                option_number=1,
                text=(
                    "Como uma atividade espontânea, que possa começar e terminar sem planejamento ou compromisso significativo."
                ),
                ctg_tags=(),
                mod_tags=("FAST-PACE",),
                semantic_tags=(),
                filter_tags=("LOW-COMMITMENT", "SHORT-PLAYTIME", "FREE-TO-PLAY", "LOW-DIFFICULTY"),
                exclude_tags=("EXCLUDE-HARDCORE", "EXCLUDE-COMPETITIVE", "EXCLUDE-MMO"),
            ),
            _build_option(
                question_id=8,
                option_number=2,
                text=(
                    "Como um projeto pessoal de longo prazo, com objetivos, planejamento e progressão gradual."
                ),
                ctg_tags=("ROLE-PLAYING", "STRATEGY"),
                mod_tags=("PLANNING",),
                semantic_tags=("NARRATIVE", "PLANNING", "IMMERSION", "MANAGEMENT"),
                filter_tags=("LONG-PLAYTIME",),
            ),
            _build_option(
                question_id=8,
                option_number=3,
                text=(
                    "Como uma oportunidade de conhecer diferentes propostas, sem precisar assumir um compromisso antecipado."
                ),
                ctg_tags=(),
                mod_tags=("DISCOVERY",),
                semantic_tags=("EXPLORATION", "DISCOVERY"),
                operational_flags=("NO-ADDITIONAL-PREFERENCE",),
            ),
            _build_option(
                question_id=8,
                option_number=4,
                text=(
                    "Como parte de uma programação de experiências que gostaria de conhecer gradualmente."
                ),
                ctg_tags=(),
                mod_tags=("PLANNING",),
                semantic_tags=("PLANNING", "DISCOVERY"),
                operational_flags=("NO-ADDITIONAL-PREFERENCE",),
            ),
        ),
    ),
    QuestionData(
        question_id=9,
        prompt=(
            "Qual destas características faria você perder a vontade de continuar uma experiência?"
        ),
        is_single_choice=True,
        options=(
            _build_option(
                question_id=9,
                option_number=1,
                text=(
                    "Uma estrutura que dependa excessivamente de disputas competitivas contra outros jogadores."
                ),
                ctg_tags=(),
                mod_tags=(),
                semantic_tags=(),
                exclude_tags=("EXCLUDE-COMPETITIVE", "EXCLUDE-PVP"),
            ),
            _build_option(
                question_id=9,
                option_number=2,
                text=(
                    "Uma exigência de tempo muito elevada, que torne difícil conciliar o jogo com outras atividades."
                ),
                ctg_tags=(),
                mod_tags=(),
                semantic_tags=(),
                exclude_tags=("EXCLUDE-LONG-PLAYTIME", "EXCLUDE-HIGH-COMMITMENT"),
            ),
            _build_option(
                question_id=9,
                option_number=3,
                text=(
                    "Uma experiência fundamentada em horror, medo ou tensão psicológica constante."
                ),
                ctg_tags=(),
                mod_tags=(),
                semantic_tags=(),
                exclude_tags=("EXCLUDE-HORROR", "EXCLUDE-HIGH-TENSION"),
            ),
            _build_option(
                question_id=9,
                option_number=4,
                text="Uma progressão lenta e contemplativa, com pouca variedade de atividades.",
                ctg_tags=(),
                mod_tags=(),
                semantic_tags=(),
                exclude_tags=("EXCLUDE-SLOW-PACED", "EXCLUDE-CONTEMPLATIVE"),
            ),
        ),
    ),
    QuestionData(
        question_id=10,
        prompt=(
            "Quando duas pessoas recomendam jogos completamente diferentes, como você costuma decidir em quem confiar?"
        ),
        is_single_choice=True,
        options=(
            _build_option(
                question_id=10,
                option_number=1,
                text=(
                    "Dou preferência àquele que apresenta uma recepção geral mais positiva entre os jogadores."
                ),
                ctg_tags=(),
                mod_tags=("EVALUATIONS",),
                semantic_tags=(),
                filter_tags=("VERY-POSITIVE-REVIEWS", "POSITIVE-REVIEWS", "ALL-TIME-REVIEWS"),
            ),
            _build_option(
                question_id=10,
                option_number=2,
                text=(
                    "Procuro verificar qual recomendação apresenta argumentos mais sólidos e avaliações bem fundamentadas."
                ),
                ctg_tags=(),
                mod_tags=("EVALUATIONS",),
                semantic_tags=(),
                filter_tags=("REVIEW-CREDIBILITY", "REVIEW-QUALITY", "ALL-TIME-REVIEWS"),
            ),
            _build_option(
                question_id=10,
                option_number=3,
                text=(
                    "Considero mais importante conhecer o histórico e as preferências de quem está recomendando."
                ),
                ctg_tags=(),
                mod_tags=("EVALUATIONS",),
                semantic_tags=(),
                filter_tags=("CURATOR-APPROVED", "TRUSTED-RECOMMENDATIONS"),
            ),
            _build_option(
                question_id=10,
                option_number=4,
                text=(
                    "Prefiro experimentar por conta própria, sem atribuir muita importância às avaliações disponíveis."
                ),
                ctg_tags=(),
                mod_tags=(),
                semantic_tags=(),
                operational_flags=("NO-REVIEW-PREFERENCE",),
            ),
        ),
    ),
    QuestionData(
        question_id=11,
        prompt=(
            "Imagine que encontrou um jogo que corresponde perfeitamente ao que procura. Qual seria sua principal motivação para adquiri-lo?"
        ),
        is_single_choice=True,
        options=(
            _build_option(
                question_id=11,
                option_number=1,
                text="Quero algo que apresente qualidade comprovada e justifique o investimento.",
                ctg_tags=(),
                mod_tags=("EVALUATIONS",),
                semantic_tags=(),
                filter_tags=(
                    "POSITIVE-REVIEWS",
                    "VERY-POSITIVE-REVIEWS",
                    "HIGH-REVIEW-SCORE",
                    "HIGH-VALUE",
                ),
            ),
            _build_option(
                question_id=11,
                option_number=2,
                text=(
                    "Minha preferência atual é encontrar experiências gratuitas, sem precisar realizar compras."
                ),
                ctg_tags=(),
                mod_tags=(),
                semantic_tags=(),
                filter_tags=("FREE-TO-PLAY", "FREE-TO-PLAY-ONLY"),
            ),
            _build_option(
                question_id=11,
                option_number=3,
                text=(
                    "Não tenho uma política específica de gastos: avalio cada jogo individualmente."
                ),
                ctg_tags=(),
                mod_tags=(),
                semantic_tags=(),
                operational_flags=("NO-PRICE-PREFERENCE",),
            ),
            _build_option(
                question_id=11,
                option_number=4,
                text=(
                    "Se encontrei exatamente aquilo que procurava, estou disposto a pagar pelo jogo."
                ),
                ctg_tags=(),
                mod_tags=(),
                semantic_tags=(),
                operational_flags=("NO-PRICE-RESTRICTION",),
            ),
        ),
    ),
    QuestionData(
        question_id=12,
        prompt="Se pudesse escolher o próximo jogo com base em uma única expectativa, qual seria?",
        options=(
            _build_option(
                question_id=12,
                option_number=1,
                text=(
                    "Experimentar algo que desafie minha capacidade de raciocínio, precisão e domínio das mecânicas."
                ),
                ctg_tags=(),
                mod_tags=("DIFFICULTY",),
                semantic_tags=("MASTERY", "CHALLENGE", "PRECISION"),
            ),
            _build_option(
                question_id=12,
                option_number=2,
                text=(
                    "Encontrar uma experiência que amplie meus interesses e me apresente algo que jamais teria procurado espontaneamente."
                ),
                ctg_tags=(),
                mod_tags=("DISCOVERY",),
                semantic_tags=("DISCOVERY", "EXPERIMENTATION"),
                filter_tags=("LOW-POPULARITY",),
                operational_flags=("DIVERSIFY-RECOMMENDATIONS",),
            ),
            _build_option(
                question_id=12,
                option_number=3,
                text=(
                    "Encontrar uma experiência que proporcione interação, cooperação e momentos compartilhados."
                ),
                ctg_tags=(),
                mod_tags=("MULTIPLAYER",),
                semantic_tags=("SOCIAL", "COOPERATION"),
                filter_tags=("MULTIPLAYER",),
            ),
            _build_option(
                question_id=12,
                option_number=4,
                text=(
                    "Descobrir algo agradável, acessível e adequado para aproveitar os momentos de descanso."
                ),
                ctg_tags=(),
                mod_tags=("RELAXATION",),
                semantic_tags=("TRANQUILITY", "ACCESSIBILITY"),
                filter_tags=("LOW-COMMITMENT", "LOW-DIFFICULTY", "SHORT-PLAYTIME"),
            ),
        ),
    ),
)


# 1 = questionário original; 2 a 4 = "Novos Questionários.pdf". Os quatro têm 12 questões, 4 delas de escolha única.
QUESTIONNAIRES: Dict[int, Questionnaire] = {
    qid: Questionnaire(qid, questions)
    for qid, questions in enumerate(
        (QUESTIONNAIRE_QUESTIONS, _QUESTIONS_2, _QUESTIONS_3, _QUESTIONS_4), start=1
    )
}
DEFAULT_QUESTIONNAIRE_ID: int = 1


def get_questionnaire(questionnaire_id: int = DEFAULT_QUESTIONNAIRE_ID) -> Questionnaire:
    """Questionário pelo número (1 a 4)."""
    if questionnaire_id not in QUESTIONNAIRES:
        raise ValueError(f"Questionário {questionnaire_id} não existe (use {sorted(QUESTIONNAIRES)}).")
    return QUESTIONNAIRES[questionnaire_id]


# Atalho do questionário 1 (original).
OPTIONS_BY_ID: Dict[str, OptionData] = QUESTIONNAIRES[1].options_by_id
