"""Etapa 3 da ribbon, «Cargas» (I2 da revisão do código, 10/12/2026: um arquivo por etapa, para os
botões novos de uma frente não colidirem com os das outras em `ribbon.py`). Sem Qt."""
from __future__ import annotations

from estructo_ui.ribbon_dados import AbaRibbon, Etapa, GrupoRibbon, _g, _p

# R.13 (24/12/2026): «Casos e combinações» (2 comandos) e «Ações horizontais» (3) entram na aba Cargas
ETAPA = Etapa(3, "Cargas", "cargas", (
    AbaRibbon("Cargas", (
        GrupoRibbon("Criar", (_g("modelagem.cargas", "Cargas", "cargas", palavras=("ações",)),
                              _p("modelagem.carga_pontual", "Carga pontual", "carga_pontual", palavras=("concentrada",)),
                              _p("modelagem.carga_distribuida", "Carga distribuída", "carga_distribuida",
                                 palavras=("linear", "área")),
                              _p("cargas.parede_laje", "Parede sobre laje", "parede_laje",       # D-467
                                 palavras=("alvenaria", "linear", "parede")),
                              _p("cargas.linear_viga", "Carga em trecho de viga", "carga_trecho_viga",   # D-467
                                 palavras=("linear", "parcial", "trecho")),
                              _p("cargas.adicional_laje", "Adicional em laje", "carga_adicional_laje",
                                 palavras=("área", "clique")),                                       # D-468
                              _p("cargas.area_regiao", "Carga em região da laje", "carga_regiao_laje",  # D-468
                                 palavras=("área", "polígono", "região")),
                              _p("cargas.reservatorio", "Reservatório", "carga_reservatorio",               # D-470
                                 palavras=("caixa d'água", "água", "tanque", "Fortlev", "circular")),
                              _p("cargas.area_viga_faixa", "Por área sobre viga-faixa", "carga_area_viga_faixa"))),
        # D.2L, pedidos MOD-14 a MOD-16 de 07/11/2026
        GrupoRibbon("Elementos", (_g("cargas.ler", "Ler cargas", "ler_cargas", palavras=("cargas do modelo", "listar")),
                                  _p("cargas.pilares", "Cargas em pilares", "cargas_pilares"),
                                  _p("cargas.impacto", "Impacto em pilares", "impacto_pilar",       # D-465
                                     palavras=("estacionamento", "veículo", "garagem", "choque")),
                                  _p("cargas.peitoris", "Peitoris", "peitoril", palavras=("parapeito", "platibanda")),
                                  _p("cargas.empuxo", "Empuxo", "empuxo", palavras=("solo", "água")),
                                  _p("cargas.movel", "Carga móvel", "carga_movel", palavras=("trem-tipo",)),
                                  _p("cargas.importar", "Importar concentradas", "importar_cargas"))),
        GrupoRibbon("Cobertura e reservatórios", (
            _g("cargas.plano_cobertura", "Plano de cobertura", "plano_cobertura",
               palavras=("telhado", "duas águas", "quatro águas", "telha", "trama", "estrutura metálica")),
            _g("cargas.reservatorios", "Reservatórios", "reservatorio",
               palavras=("caixa d'água", "boiler", "catálogo")))),
        GrupoRibbon("Combinações", (_g("cargas.casos", "Casos de carga", "casos_carga",      # D-460
                                       palavras=("caso", "permanente", "acidental", "variável")),
                                    _g("modelagem.combinacoes", "Combinações", "combinacoes",
                                       palavras=("casos", "ELU", "ELS"))), ("gama_f",)),
        GrupoRibbon("Ações horizontais", (_g("analise.acoes", "Ações", "acoes_horizontais"),
                              _p("cargas.vento", "Vento", "vento", palavras=("NBR 6123",)),
                              _p("cargas.desaprumo", "Desaprumo", "desaprumo", palavras=("imperfeições",)))),
    )),
))
