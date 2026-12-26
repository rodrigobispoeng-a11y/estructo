"""K.3d3b: leitura dos catálogos de lajes do TQS, arquivos de texto da instalação do usuário (nunca copiados para o
repositório). Sem Qt. Decisão do Eng. Rodrigo em 12/11/2026: lajes nervuradas e treliçadas por catálogo, como o TQS.

FABNER.DAT (fôrmas de nervurada): seções `[Fabricante]` e linhas `"nome",capa,H,peso,TMh,EIh,ESh,TMv,EIv,ESv,Ih,Iv,V`.
Leitura (D-96), pelas telas "Nervurada T" do TQS e conferida pela coluna de inércia (a seção T calculada concorda com
ela na mediana do catálogo do TQS V22):
- capa e H (altura da nervura) em cm; peso do enchimento em tf/m³ (0 = fôrma vazia, cubeta);
- por direção (h = horizontal, nervuras que correm em x; v = vertical): TM, tamanho médio do vazio; EI e ES,
  largura da nervura embaixo e em cima (cm). Intereixo = TM + (EI + ES)/2. ES = 0 é lido como nervura retangular
  (ES = EI), com aviso (blocos de concreto do catálogo);
- inércias da seção T de uma nervura (cm⁴) e volume da fôrma (cm³), 0 quando o catálogo não dá.
ENCHTRE.DAT (enchimentos de treliçada e mista): seções `[Tipo]` (o nome vem completado com NUL) e linhas
`"nome",H,largura_inferior,largura_superior,comprimento,calha,peso` (cm; peso em kgf/m³: a tela mostra 0,018 tf/m³ para
18). A nervura entre dois blocos tem, em cima, a base da vigota menos (largura superior − inferior), e o intereixo é
largura inferior + base da vigota (telas "Treliçada" e "Mista"). A coluna c5 é a «Calha transversal» (cm) do bloco em
cada ponta (editor de blocos do TQS; 4,5 nos bidirecionais, D-2541): entre dois blocos fica a nervura de 2 · calha.
Conversão tf→kN pelo fator explícito 9,80665 (D-17).
"""
from __future__ import annotations

import csv
from dataclasses import dataclass, field

from estructo.modelo.formas_nervura import FormaNervura, SecaoNervura, secao_da_nervura
from estructo.tqs import texto_de_bytes
from estructo.unidades import KN_POR_TF

TF_KN = KN_POR_TF          # D-17 (ADR-0001): peso de material do catálogo, não carga de caso
CM = 0.01
TOLERANCIA_INERCIA = 0.01  # diferença relativa aceita entre a inércia calculada e a do catálogo


@dataclass
class FormaCatalogo:
    fabricante: str
    forma: FormaNervura
    capa: float                                   # m
    peso_enchimento: float                        # kN/m³ (0 = fôrma vazia)
    inercia_catalogo: tuple[float, float]         # m⁴, (horizontal, vertical); 0 = não informada
    volume_forma: float                           # m³
    avisos: list[str] = field(default_factory=list)

    def secao(self, direcao: str) -> SecaoNervura | None:
        return secao_da_nervura(self.forma, direcao, self.capa)


@dataclass(frozen=True)
class Enchimento:
    fabricante: str
    nome: str
    altura: float               # m
    largura_inferior: float     # m
    largura_superior: float     # m
    comprimento: float          # m
    calha: float                # m, calha transversal em cada ponta (D-2541)
    peso_especifico: float      # kN/m³

    def largura_nervura(self, base_vigota: float) -> float:
        """Largura da nervura em cima (bl das telas do TQS) para a base da vigota (ou do perfil) dada, em m."""
        return base_vigota - (self.largura_superior - self.largura_inferior)

    def intereixo(self, base_vigota: float) -> float:
        return self.largura_inferior + base_vigota


def _linhas(conteudo):
    """(número da linha, seção atual, campos) das linhas de dados; seções e linhas em branco ficam de fora."""
    secao = ""
    for n, linha in enumerate(texto_de_bytes(conteudo).split("\n"), start=1):
        linha = linha.replace("\x00", "").strip()
        if not linha:
            continue
        if linha.startswith("["):
            secao = linha.strip("[]").strip()
            continue
        yield n, secao, [c.strip() for c in next(csv.reader([linha]))]


def _numeros(n, campos, quantos):
    try:
        valores = [float(c) for c in campos[1:]]
    except ValueError:
        raise ValueError(f"linha {n}: número inválido em {campos!r}") from None
    if len(valores) != quantos:
        raise ValueError(f"linha {n}: esperados {quantos} números, lidos {len(valores)}")
    return valores


def ler_formas(conteudo: bytes | str) -> list[FormaCatalogo]:
    saida = []
    for n, fabricante, campos in _linhas(conteudo):
        capa, h, peso, *direcoes, ih, iv, volume = _numeros(n, campos, 12)
        avisos = []
        medidas = {}
        for d, (tm, ei, es) in zip(("x", "y"), (direcoes[0:3], direcoes[3:6])):
            if tm > 0 and es == 0:
                avisos.append(f"{campos[0]}: largura da nervura em cima não informada em {d}; nervura retangular "
                              "(em cima = embaixo, D-96)")
                es = ei
            e = tm + (ei + es) / 2
            medidas[d] = (e, e - ei, e - es) if tm > 0 else (0.0, 0.0, 0.0)
        tipo = "bidirecional" if medidas["y"][0] > 0 else "unidirecional"
        forma = FormaNervura(campos[0], fabricante, tipo, h * CM,
                             *(v * CM for v in medidas["x"]), *(v * CM for v in medidas["y"]))
        saida.append(FormaCatalogo(fabricante, forma, capa * CM, peso * TF_KN, (ih * 1e-8, iv * 1e-8), volume * 1e-6,
                                   avisos))
    return saida


def inercia_difere(item: FormaCatalogo, direcao: str = "x") -> float | None:
    """Diferença relativa (calculada − catálogo)/catálogo quando passa de TOLERANCIA_INERCIA; None se concorda ou se o
    catálogo não traz a inércia (ou traz medidas incoerentes, que não formam seção)."""
    ref = item.inercia_catalogo[0 if direcao == "x" else 1]
    try:
        secao = item.secao(direcao)
    except ValueError:
        return None
    if not ref or secao is None:
        return None
    dif = (secao.inercia - ref) / ref
    return dif if abs(dif) > TOLERANCIA_INERCIA else None


def ler_enchimentos(conteudo: bytes | str) -> list[Enchimento]:
    saida = []
    for n, tipo, campos in _linhas(conteudo):
        h, b_inf, b_sup, comp, c5, peso = _numeros(n, campos, 6)
        saida.append(Enchimento(tipo, campos[0], h * CM, b_inf * CM, b_sup * CM, comp * CM, c5 * CM,
                                peso / 1000 * TF_KN))
    return saida
