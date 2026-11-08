"""Catálogo de categorias semânticas, tipos de linha e estilos de texto do desenho de armação (ROADMAP F.2). Sem Qt.

Padrão em `dados/armacao-padrao.json`, com os valores de `docs/desenho/PADRAO-DESENHO-ARMACAO.md` (seções 3.2, 3.3
e 4.1). Os níveis e cores são observações dos DXFs de exemplo do TQS, não regra normativa: o escritório edita uma
cópia no template. A categoria é a fonte da verdade; o nível TQS sai daqui por tipo de desenho (PLANEJAMENTO 13.5).
Alturas de texto ficam em mm de papel e nunca são digitadas em unidade de desenho (4.1).

D-05 respondida em 08/11/2026 (níveis próprios e arquivo único de conversão, ROADMAP F.5). Pendente: D-08 (escala do pilar). Não afetam este catálogo.
"""
from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass
from pathlib import Path

ARQUIVO_PADRAO = Path(__file__).with_name("dados") / "armacao-padrao.json"
LINHA_CONTINUA = "continua"
_CHAVE = re.compile(r"^arm(\.[a-z_]+)+$")
_CHAVE_TEXTO = re.compile(r"^texto\.[a-z_]+$")
# Um arquivo do escritório pode mudar valores, mas não tirar o que os desenhos usam (3.2 e 4.1).
CATEGORIAS_OBRIGATORIAS = (
    "arm.barra.posicao", "arm.barra.rebatida", "arm.barra.corte", "arm.texto.posicao", "arm.cota", "arm.cota.auxiliar",
    "arm.forma", "arm.forma.secao", "arm.apoio", "arm.eixo", "arm.projecao", "arm.oculta", "arm.titulo",
    "arm.titulo.corte", "arm.multiplicador", "arm.nivel", "arm.metadado", "arm.tela", "arm.protensao", "arm.direcao")
ESTILOS_OBRIGATORIOS = ("texto.corrente", "texto.faixa", "texto.barras_secao", "texto.apoio", "texto.titulo_corte",
                        "texto.titulo", "texto.multiplicador", "texto.prancha")


class CatalogoInvalido(ValueError):
    pass


@dataclass(frozen=True)
class Categoria:
    chave: str
    conteudo: str
    niveis_tqs: tuple[int, ...]
    cor: int            # ACI; negativa = camada desligada (convenção DXF)
    linha: str          # LINHA_CONTINUA ou nome de TipoLinha
    nota: str = ""      # simplificação ou hipótese em relação à 3.2


@dataclass(frozen=True)
class TipoLinha:
    nome: str
    padrao_mm: tuple[float, ...]   # traço > 0, espaço < 0, ponto = 0, em mm de papel
    tqs: str                       # nome correspondente na exportação "compatível TQS"
    nota: str = ""


@dataclass(frozen=True)
class EstiloTexto:
    chave: str
    uso: str
    altura_mm: float               # em papel

    def altura_no_desenho_m(self, escala: float) -> float:
        """Altura em metros de modelo para a escala 1:`escala` (ex.: 2,0 mm a 1:50 → 0,100 m)."""
        if not (isinstance(escala, (int, float)) and math.isfinite(escala) and escala > 0):
            raise ValueError("escala inválida")
        return self.altura_mm * escala / 1000.0


@dataclass(frozen=True)
class CatalogoArmacao:
    categorias: tuple[Categoria, ...]
    tipos_linha: tuple[TipoLinha, ...]
    estilos_texto: tuple[EstiloTexto, ...]

    def categoria(self, chave: str) -> Categoria:
        for c in self.categorias:
            if c.chave == chave:
                return c
        raise KeyError(chave)

    def estilo(self, chave: str) -> EstiloTexto:
        for e in self.estilos_texto:
            if e.chave == chave:
                return e
        raise KeyError(chave)

    def tipo_linha(self, nome: str) -> TipoLinha:
        for t in self.tipos_linha:
            if t.nome == nome:
                return t
        raise KeyError(nome)

    def nivel_tqs(self, chave: str) -> int:
        """Nível TQS principal da categoria no desenho de elemento (o primeiro da lista)."""
        return self.categoria(chave).niveis_tqs[0]


def _erro(msg: str) -> CatalogoInvalido:
    return CatalogoInvalido(f"Catálogo de armação: {msg}")


def de_dados(dados: dict) -> CatalogoArmacao:
    """Monta e valida o catálogo. Erros dizem o item e o campo."""
    if not isinstance(dados, dict) or dados.get("versao") != 1:
        raise _erro("versão não suportada (esperada 1)")
    try:
        for t in dados["tipos_linha"]:
            if not isinstance(t["padrao_mm"], list):
                raise ValueError(f"padrão de {t.get('nome')} deve ser lista")
        tipos = tuple(TipoLinha(str(t["nome"]), tuple(float(x) for x in t["padrao_mm"]), str(t["tqs"]),
                                str(t.get("nota", ""))) for t in dados["tipos_linha"])
        categorias = tuple(Categoria(str(c["chave"]), str(c["conteudo"]), tuple(c["niveis_tqs"]), c["cor"],
                                     str(c["linha"]), str(c.get("nota", ""))) for c in dados["categorias"])
        estilos = tuple(EstiloTexto(str(e["chave"]), str(e["uso"]), e["altura_mm"]) for e in dados["estilos_texto"])
    except (KeyError, TypeError, ValueError) as ex:
        raise _erro(f"campo ausente ou inválido ({ex})") from None
    nomes_linha = {t.nome for t in tipos}
    if len(nomes_linha) != len(tipos):
        raise _erro("tipo de linha repetido")
    for t in tipos:
        if not t.padrao_mm or not all(math.isfinite(x) for x in t.padrao_mm) or t.padrao_mm[0] <= 0:
            raise _erro(f"tipo de linha {t.nome}: padrão deve começar por um traço positivo")
        if not any(x < 0 for x in t.padrao_mm):
            raise _erro(f"tipo de linha {t.nome}: padrão sem espaço (valor negativo) seria linha contínua")
    vistas = set()
    for c in categorias:
        if not _CHAVE.match(c.chave):
            raise _erro(f"chave de categoria inválida: {c.chave!r}")
        if c.chave in vistas:
            raise _erro(f"categoria repetida: {c.chave}")
        vistas.add(c.chave)
        if not c.niveis_tqs or not all(isinstance(n, int) and not isinstance(n, bool) and 0 <= n <= 255
                                       for n in c.niveis_tqs):
            raise _erro(f"{c.chave}: níveis TQS devem ser inteiros de 0 a 255")
        if not isinstance(c.cor, int) or isinstance(c.cor, bool) or not 1 <= abs(c.cor) <= 255:
            raise _erro(f"{c.chave}: cor ACI deve ser de 1 a 255 (negativa = desligada)")
        if c.linha != LINHA_CONTINUA and c.linha not in nomes_linha:
            raise _erro(f"{c.chave}: tipo de linha desconhecido {c.linha!r}")
    chaves_texto = set()
    for e in estilos:
        if not _CHAVE_TEXTO.match(e.chave) or e.chave in chaves_texto:
            raise _erro(f"estilo de texto inválido ou repetido: {e.chave!r}")
        chaves_texto.add(e.chave)
        if not isinstance(e.altura_mm, (int, float)) or isinstance(e.altura_mm, bool) \
                or not math.isfinite(e.altura_mm) or not 0.5 <= e.altura_mm <= 20.0:
            raise _erro(f"{e.chave}: altura em papel deve ficar entre 0,5 e 20 mm")
    faltam = [k for k in CATEGORIAS_OBRIGATORIAS if k not in vistas] + \
             [k for k in ESTILOS_OBRIGATORIOS if k not in chaves_texto]
    if faltam:
        raise _erro(f"faltam itens obrigatórios: {', '.join(faltam)}")
    return CatalogoArmacao(categorias, tipos, estilos)


def carregar(caminho: str | Path = ARQUIVO_PADRAO) -> CatalogoArmacao:
    try:
        dados = json.loads(Path(caminho).read_text(encoding="utf-8"))
    except json.JSONDecodeError as ex:
        raise _erro(f"JSON inválido em {Path(caminho).name}: {ex}") from None
    return de_dados(dados)


def padrao() -> CatalogoArmacao:
    return carregar(ARQUIVO_PADRAO)
