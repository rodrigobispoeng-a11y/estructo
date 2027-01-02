"""AS.2z7: as fixações das telhas, da Isotelha e do Isofachada e os detalhes do steel deck como detalhes típicos da biblioteca do escritório, um por figura
(pedido do Eng. Rodrigo, 02/01/2027). Os desenhos são os mesmos do «Gerar detalhamento», sem o nome da viga e sem a espessura da chapa, que são da obra, e nas camadas
da planta de fôrmas (`desenho.padrao_tipicos`). `tools/tipicos_metalicos.py` os põe na biblioteca padrão. Sem Qt."""
from __future__ import annotations

import dataclasses
import re
from types import SimpleNamespace

from estructo.aplicacoes import metalica_deck_detalhes as dt_deck
from estructo.aplicacoes import metalica_fixacoes_paineis_mais as paineis_mais
from estructo.aplicacoes import metalica_fixacoes_telhas_mais as telhas_mais
from estructo.aplicacoes import metalica_fixacoes_tipicas as ft
from estructo.aplicacoes.metalica_folha import (
    N_CHAPA,
    N_CHUMBADOR,
    N_CONCRETO,
    N_COTA,
    N_EIXO,
    N_FURO,
    N_OCULTA,
    N_PERFIL,
    N_SUBTITULO,
    N_TITULO,
    _Folha,
)
from estructo.desenho import detalhes_tipicos as dt
from estructo.desenho import documento as dd
from estructo.desenho import padrao_tipicos as pt
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import perfis_metalicos as pf
from estructo.modelo import produtos_fechamento as pr

TELHAS, STEEL_DECK = "Telhas e fachadas", "Steel deck"
NIVEL = {N_PERFIL: 1, N_CONCRETO: 1, N_CHAPA: 174, N_FURO: 30, N_OCULTA: 30, N_EIXO: 30, N_CHUMBADOR: 30, N_COTA: 221, N_SUBTITULO: 105, N_TITULO: 105}      # o resto são textos e chamadas
PRODUTOS = (                                                 # (começo do nome, produto, variante, origem)
    ("TELHA-TP40", "Trapezoidal 40/980", "0,50 mm", "manual de instalação da telha TP-40"),
    ("ISOTELHA", "Isotelha trapezoidal 1000", "PIR 30 mm", "manual de instalação da Isotelha Trapezoidal"),
    ("ISOFACHADA", "Isofachada 1100", "50 mm", "manual de instalação do Painel Isofachada"),
    ("ISOFACHADA-RB", "Isofachada 1100", "50 mm", "manual de instalação do Isofachada RB"),
)
APOIO_DA_TELHA, APOIO_DO_PAINEL = "Ue 150 × 60 × 20 × 2,00", "Ue 200 × 75 × 25 × 2,65"
DO_PRODUTO = {ft.NO_APOIO: "APOIO", ft.COSTURA: "COSTURA", ft.TRANSPASSE: "TRANSPASSE", ft.CUMEEIRA: "CUMEEIRA", ft.RUFO: "RUFO-LATERAL", ft.DO_ALTO: "RUFO-ALTO", ft.UM_NO_OUTRO: "TRANSPASSE-RUFOS",
              ft.ENCAIXE: "ENCAIXE", ft.TRAPEZOIDAL: "CUMEEIRA", ft.POR_DENTRO: "CUMEEIRA-INTERNO", ft.TIPO_A: "LATERAL-TIPO-A", ft.TIPO_B: "LATERAL-TIPO-B", ft.DA_FRENTE: "BEIRAL",
              ft.PAINEL: "FIXACAO", ft.U_DO_PISO: "PE-NO-PISO", ft.SUSPENSO: "PE-SUSPENSO", ft.TOPO: "TOPO", ft.CANTO: "CANTO", ft.EMENDA: "EMENDA"}
DO_DECK = {"APOIO INTERNO": "APOIO-INTERNO", "BORDA NA PONTA DAS CHAPAS": "BORDA-PONTA", "BORDA AO LONGO DAS CHAPAS": "BORDA-AO-LONGO", "VIGA AO LONGO DAS CHAPAS": "VIGA-AO-LONGO",
           "TRANSPASSE DAS CHAPAS": "TRANSPASSE", "EMENDA DE TOPO DAS CHAPAS": "EMENDA-TOPO", "VIGA MISTA": "VIGA-MISTA", "LAJE MISTA": "LAJE-MISTA", "FIXAÇÃO DO PINO": "PINO",
           "BORDA DA LAJE": "CANTO", "COSTURA DAS CHAPAS": "COSTURA", "FÔRMA NO PILAR": "NO-PILAR"}


MAIS = {"TELHA-TP40": telhas_mais.FIGURAS, "ISOFACHADA": paineis_mais.FIGURAS}                    # as que a obra não tem de onde tirar: só na biblioteca


class _Generica(_Folha):
    """A folha que escreve os textos sem o que é da obra."""

    def __init__(self, espessura: str = "") -> None:
        super().__init__(ft.ESCALA)
        self.espessura = espessura

    def sem_a_obra(self, texto: str) -> str:
        return _generico(texto, self.espessura)

    def texto(self, nivel, texto, *args, **k) -> None:
        if texto := self.sem_a_obra(texto):
            super().texto(nivel, texto, *args, **k)

    def sublinhado(self, texto: str, *args, **k) -> None:
        super().sublinhado(self.sem_a_obra(texto), *args, **k)


def das_telhas() -> list[dt.DetalheTipico]:
    """Todas as figuras dos manuais, cada uma um detalhe."""
    saida = []
    for comeco, nome, variante, origem in PRODUTOS:
        p = pr.produtos()[nome]
        v = next(x for x in p.variantes if x.nome == variante)
        if comeco.endswith("-RB"):
            p = dataclasses.replace(p, nome="Isofachada RB 1040", util=1.04)
        d = SimpleNamespace(p=SimpleNamespace(produto=p, variante=v, faces=[]), arremates=[], macro=SimpleNamespace(tipo=cj.REVESTIR if comeco.startswith("ISOFACHADA") else cj.COBRIR, parametros={}))
        do_painel = comeco.startswith("ISOFACHADA")
        fazer, medidas = ft.figuras(p, [d], pf.perfil(APOIO_DO_PAINEL if do_painel else APOIO_DA_TELHA))
        nomes = {**{t: DO_PRODUTO[t] for t in fazer if t in DO_PRODUTO}, **{t: n for t, (n, _f) in MAIS.get(comeco, {}).items()}}
        for titulo, figura in [*((t, g) for t, g in fazer.items() if t in nomes), *((t, g) for t, (_n, g) in MAIS.get(comeco, {}).items())]:
            f = _Generica(variante if comeco == "TELHA-TP40" else "")
            figura(f, medidas, 0.0, 0.0)
            f.em(0.0, 0.0)
            f.sublinhado(titulo, (f.caixa()[0], f.caixa()[3] + 9.0 * f.mm))
            saida.append(_detalhe(f, f"DET-{comeco}-{nomes[titulo]}", TELHAS, f"{titulo[0]}{titulo[1:].lower()}, pelo {origem}, da Kingspan Isoeste (AS.2z7)"))
    return saida


def do_steel_deck(o, lajes) -> list[dt.DetalheTipico]:
    """Os cortes e os detalhes típicos da laje de steel deck da obra `o` (`metalica_steel_deck.areas`)."""
    return [_detalhe(f, f"DET-STEEL-DECK-{DO_DECK[titulo]}", STEEL_DECK, f"{titulo[0]}{titulo[1:].lower()}, laje de steel deck (AS.2z7)")
            for titulo, f in dt_deck.avulsos(o, lajes, lambda: _Generica(lajes[0].valores["espessura"]))]


def _generico(texto: str, espessura: str) -> str:
    """Sem o que é da obra: os perfis, a letra do corte, a espessura da chapa e as barras do apoio."""
    if espessura:
        texto = "" if texto == espessura else re.sub(rf", {re.escape(espessura)}$", "", texto)
    texto = re.sub(r"^(TERÇA|LONGARINA|VIGA|PILAR) [A-Z].*\d$", r"\1", texto)
    texto = re.sub(r"^[A-Z]{1,3}\d+  .*", "VIGA", texto)
    texto = re.sub(r"^N\d+ ø.*", "BARRAS SOBRE O APOIO", texto)
    return re.sub(r"^CORTE [A-Z] - ", "", texto)


def _detalhe(f: _Folha, nome: str, categoria: str, descricao: str) -> dt.DetalheTipico:
    x0, y0 = f.caixa()[:2]
    for x in f.objetos:
        peca = x.primitiva if x.primitiva is not None else x.anotacao
        peca.pontos = [(float(p[0] - x0), float(p[1] - y0)) for p in peca.pontos]
        x.nivel, x.conjunto = NIVEL.get(x.nivel, pt.NIVEL_TEXTO), ""
    niveis = [dd.NivelDesenho(n, pt.nome_do_nivel(n)) for n in sorted({x.nivel for x in f.objetos})]
    return dd.para_detalhe(dd.DocumentoDesenho(tipo="detalhe_tipico", nome=nome, escala=f.escala, niveis=niveis, objetos=f.objetos), categoria, descricao)
