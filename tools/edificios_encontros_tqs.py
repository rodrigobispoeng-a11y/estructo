"""Edifícios de teste dos encontros de vigas (pedido do Eng. Rodrigo, 29/11/2026 21h43 UTC: «talvez eu tenha ajustado;
crie edifícios testes com essas situações para melhor validação»).

Na FOR0004 do Guilherme-Anna sobram diferenças de fôrma entre o Estructo e o TQS que podem ser edição manual do desenho.
Estes edifícios reproduzem cada situação num modelo pequeno, montado e processado no TQS SEM edição à mão (frente Ponte
TQS × Estructo), para servir de referência limpa: o Estructo importa a pasta do TQS (LDF) e confere a planta contra o
`FOR<nnnn>.DXF` (`estructo.tqs.formas_dxf.conferir_edificio`).

Cinco edifícios, uma planta «Térreo» cada (cota 3,20 m sobre a Fundação), células isoladas a cada 12 m em x. As
geometrias copiam as do 02-TERREO do Guilherme-Anna (larguras, alturas, balanços e o fora de esquadro de 1 a 3 cm),
com coordenadas redondas:

- EST-ENC-CANTOS: cantos em L. A = V203/V213 (balanço 19/80 recebendo na ponta a 12/80 fora de esquadro 2,7 cm em
  6,70 m); B = o mesmo em esquadro (controle); C = V201/V213 (duas vigas em balanço que se cruzam no canto sem apoio
  entre si, «CV» do TQS); D = canto sobre pilar 19 × 30 com larguras diferentes (12/80 e 19/45, eixos centrados).
- EST-ENC-CIRCULAR: V211/V212 (45/30 fora de esquadro 1,9 cm em 4,68 m sobre pilar circular Ø30, balanço que recebe
  a 12/30); viga 45/30 em esquadro sobre três circulares Ø30 (controle); 19/50 com canto em L e encontro em T sobre
  circular Ø40; 19/50 com a face tangente ao circular Ø40 (excentricidade).
- EST-ENC-T: encontro em T em que a viga que segue se apoia na que chega (V201 sobre as pontas em balanço de V215,
  V216, V219); variante com a que chega mais alta e mais larga; controle com a que chega apoiada na que segue.
- EST-ENC-FICTICIA: V904 (viga fictícia «FIC» com DFS 340 em apoios fictícios PF, patamar de escada) e, para separar
  as causas, uma viga normal com DFS 340 e uma fictícia sem DFS. A ponte da ida não leva FIC/PF: a ponte TQS monta
  essas pela API (ver `EXTRAS_API`).
- EST-ENC-DEGRAU: desnível por trecho (#826, V209) e o pedido da thread «Desenhar degrau do topo no detalhe da viga»
  (#828): viga 19/50 em 3 pilares (vãos de 4,90 m) com balanço de 1,50 m à esquerda, o balanço com 19/30 e DFS 20
  (fundo alinhado); variante com DFS 20 num vão interno. Carga 2,4 tf/m. A seção por trecho vai pela API (`EXTRAS_API`).

Nada aqui é projeto: são dados de entrada de teste, em tf e m, com valores redondos.

Uso: python -m tools.edificios_encontros_tqs [pasta_destino]   (grava um .estr por edifício e encontros.json)
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from estructo.modelo import Edificio, Obra, Pavimento, Projeto, arquivo
from estructo.modelo.elementos import CargaAplicada, Pilar, Viga, definir_forma, sincronizar_lances

DESTINO = Path(__file__).resolve().parents[1] / "exemplos" / "encontros-tqs"
TF = 9.80665
G_VIGA, Q_VIGA = 1.0, 0.3          # tf/m em toda viga sem carga própria (o TQS processa sem laje)
COTA, PE_DIREITO = 3.20, 3.20      # m
PASSO = 12.0                       # m entre células


class _Montador:
    def __init__(self, nome: str):
        self.fund = Pavimento("Fundação", 0.0, 0.0, "Fundação")
        self.ter = Pavimento("Térreo", COTA, PE_DIREITO, "Térreo")
        self.e = Edificio(nome, "Residencial", pavimentos=[self.fund, self.ter])
        self._np = 0
        self._nv = 0

    def pilar(self, x, y, b=0.19, h=0.30, circular=False) -> Pilar:
        self._np += 1
        p = Pilar(f"P{self._np}", x=x, y=y, nasce_pavimento_id=self.fund.id, morre_pavimento_id=self.ter.id)
        sincronizar_lances(self.e, p)
        for lc in p.lances:
            lc.b, lc.h = (b, b) if circular else (b, h)
        if circular:
            definir_forma(p, "Circular")
        self.e.pilares.append(p)
        return p

    def viga(self, pontos, b, h, apoios=(), dfs=0.0, excentricidade=0.0, g=G_VIGA, q=Q_VIGA) -> Viga:
        self._nv += 1
        v = Viga(f"V{self._nv}", b=b, h=h, pontos=[(round(x, 4), round(y, 4)) for x, y in pontos])
        v.dfs, v.excentricidade = dfs, excentricidade
        v.apoios = [a.id for a in apoios]
        v.cargas += [CargaAplicada("Permanente", g * TF), CargaAplicada("Variável", q * TF)]
        self.ter.vigas.append(v)
        return v


def cantos() -> tuple[Edificio, dict]:
    m = _Montador("Encontros Cantos")             # no TQS: EST-ENC-CANTOS
    celulas = {}
    for k, (letra, fora) in enumerate((("A", -0.027), ("B", 0.0))):
        x0 = k * PASSO
        # V203: balanço de 1,60 m à esquerda do pilar; V213: 12/80 que nasce na ponta e sobe 6,70 m até um pilar
        m.pilar(x0 + 1.60, 0.0)
        m.pilar(x0 + 6.00, 0.0)
        m.pilar(x0 + fora, 6.70, b=0.19, h=0.30)
        v203 = m.viga([(x0, 0.0), (x0 + 1.60, 0.0), (x0 + 6.00, 0.0)], 0.19, 0.80)
        v213 = m.viga([(x0, 0.0), (x0 + fora, 6.70)], 0.12, 0.80, apoios=[v203])
        celulas[letra] = {"o que": ("canto sem pilar: balanço 19/80 recebe na ponta a 12/80 "
                                    + ("fora de esquadro 2,7 cm em 6,70 m (V203/V213)" if fora else "em esquadro (controle)")),
                          "vigas": [v203.nome, v213.nome]}
    # C: V201/V213. Duas vigas em balanço que terminam no mesmo canto, cruzando-se sem apoio («CV» nos dois eixos)
    x0 = 2 * PASSO
    m.pilar(x0 + 1.62, -3.39)
    m.pilar(x0 + 6.00, -3.39)
    m.pilar(x0 - 0.07, -6.70)
    vbal = m.viga([(x0 + 1.62, -3.39), (x0 + 1.62, 0.0)], 0.19, 0.45)                     # V215: balanço de 3,39 m
    m.viga([(x0 + 1.62, -3.39), (x0 + 6.00, -3.39)], 0.19, 0.45)
    v201 = m.viga([(x0 - 0.07, 0.0), (x0 + 1.62, 0.0)], 0.12, 0.80, apoios=[vbal])         # balanço de 1,69 m
    vapo = m.viga([(x0 - 0.07, -6.70), (x0 - 0.07, -3.39), (x0 + 1.62, -3.39)], 0.30, 0.45)  # V202
    v213c = m.viga([(x0 - 0.07, -3.39), (x0 - 0.07, 0.0)], 0.12, 0.80, apoios=[vapo])      # balanço de 3,39 m
    celulas["C"] = {"o que": "canto de dois balanços que se cruzam sem apoio entre si (V201/V213, «CV»)",
                    "vigas": [v201.nome, v213c.nome]}
    # D: canto em L sobre pilar 19 × 30 com larguras diferentes e eixos centrados no pilar
    x0 = 3 * PASSO
    m.pilar(x0, 0.0)
    m.pilar(x0 + 5.0, 0.0)
    m.pilar(x0, 5.0)
    va = m.viga([(x0, 0.0), (x0 + 5.0, 0.0)], 0.12, 0.80)
    vb = m.viga([(x0, 0.0), (x0, 5.0)], 0.19, 0.45)
    celulas["D"] = {"o que": "canto em L sobre pilar 19×30, 12/80 e 19/45 com eixos centrados", "vigas": [va.nome, vb.nome]}
    return m.e, celulas


def circular() -> tuple[Edificio, dict]:
    m = _Montador("Encontros Circular")           # no TQS: EST-ENC-CIRCULAR
    celulas = {}
    for k, (letra, fora) in enumerate((("A", -0.019), ("B", 0.0))):
        x0 = k * PASSO
        # V212: 45/30 com balanço de 1,24 m embaixo (recebe a V211 na ponta), pilar 19×30, circular Ø30, pilar 19×30
        f = lambda t: x0 + fora * t / 4.684                                                       # noqa: E731
        m.pilar(f(1.244), 1.244)
        m.pilar(f(3.423), 3.423, b=0.30, circular=True)
        m.pilar(f(4.684), 4.684)
        m.pilar(x0 + 5.955, 0.0)
        v212 = m.viga([(x0, 0.0), (f(1.244), 1.244), (f(3.423), 3.423), (f(4.684), 4.684)], 0.45, 0.30)
        v211 = m.viga([(x0, 0.0), (x0 + 5.955, 0.0)], 0.12, 0.30, apoios=[v212])
        celulas[letra] = {"o que": ("45/30 sobre circular Ø30 com balanço que recebe a 12/30 no canto, "
                                    + ("fora de esquadro 1,9 cm em 4,68 m (V211/V212)" if fora else "em esquadro (controle)")),
                          "vigas": [v212.nome, v211.nome]}
    # C: 19/50 com canto em L e encontro em T sobre pilares circulares Ø40, eixos centrados
    x0 = 2 * PASSO
    for x, y in ((0, 0), (4, 0), (8, 0), (4, 4)):
        m.pilar(x0 + x, y, b=0.40, circular=True)
    m.pilar(x0, 4.0)
    vh = m.viga([(x0, 0.0), (x0 + 4.0, 0.0), (x0 + 8.0, 0.0)], 0.19, 0.50)
    vl = m.viga([(x0, 0.0), (x0, 4.0)], 0.19, 0.50)
    vt = m.viga([(x0 + 4.0, 0.0), (x0 + 4.0, 4.0)], 0.19, 0.50)
    celulas["C"] = {"o que": "19/50 em L (canto) e em T sobre circulares Ø40", "vigas": [vh.nome, vl.nome, vt.nome]}
    # D: 19/50 com a face tangente aos circulares Ø40 (eixo deslocado 0,105 m do centro)
    x0 = 3 * PASSO
    for x in (0.0, 4.0):
        m.pilar(x0 + x, 0.0, b=0.40, circular=True)
    vd = m.viga([(x0, 0.0), (x0 + 4.0, 0.0)], 0.19, 0.50, excentricidade=0.105)
    celulas["D"] = {"o que": "19/50 com a face tangente ao circular Ø40 (excentricidade 10,5 cm)", "vigas": [vd.nome]}
    return m.e, celulas


def encontro_t() -> tuple[Edificio, dict]:
    m = _Montador("Encontros T")                  # no TQS: EST-ENC-T
    celulas = {}
    # A: V201 (12/80, sem pilar) apoiada nas pontas em balanço (3,39 m) de três vigas 19/45 que chegam
    x0 = 0.0
    chegam = []
    for x in (1.55, 5.00, 8.45):
        m.pilar(x0 + x, -4.0)
        m.pilar(x0 + x, 0.0)
        chegam.append(m.viga([(x0 + x, -4.0), (x0 + x, 0.0), (x0 + x, 3.39)], 0.19, 0.45))
    segue = m.viga([(x0 - 0.07, 3.39), (x0 + 1.55, 3.39), (x0 + 5.00, 3.39), (x0 + 8.45, 3.39), (x0 + 9.50, 3.39)],
                   0.12, 0.80, apoios=chegam)
    celulas["A"] = {"o que": "a que segue (12/80) apoiada nas pontas em balanço das que chegam (19/45) (V201 × V215/V216/V219)",
                    "vigas": [segue.nome, *(v.nome for v in chegam)]}
    # B: o mesmo com a que chega mais alta e mais larga que a que segue (25/70 chega, 14/40 segue)
    x0 = 1.5 * PASSO
    chegam = []
    for x in (0.0, 5.0):
        m.pilar(x0 + x, -4.0)
        m.pilar(x0 + x, 0.0, b=0.25)
        chegam.append(m.viga([(x0 + x, -4.0), (x0 + x, 0.0), (x0 + x, 2.0)], 0.25, 0.70))
    segue = m.viga([(x0 - 1.0, 2.0), (x0, 2.0), (x0 + 5.0, 2.0), (x0 + 6.0, 2.0)], 0.14, 0.40, apoios=chegam)
    celulas["B"] = {"o que": "a que segue (14/40) apoiada nas que chegam, mais altas e largas (25/70), com pontas de 1 m",
                    "vigas": [segue.nome, *(v.nome for v in chegam)]}
    # C: controle. A que segue em pilares, a que chega apoiada nela (o caso comum)
    x0 = 3 * PASSO
    m.pilar(x0, 0.0)
    m.pilar(x0 + 8.0, 0.0)
    m.pilar(x0 + 4.0, -4.0)
    vs = m.viga([(x0, 0.0), (x0 + 8.0, 0.0)], 0.19, 0.60)
    vc = m.viga([(x0 + 4.0, -4.0), (x0 + 4.0, 0.0)], 0.19, 0.45, apoios=[vs])
    celulas["C"] = {"o que": "controle: a que chega (19/45) apoiada na que segue (19/60) em pilares", "vigas": [vs.nome, vc.nome]}
    # D: cruzamento em X sem apoio escolhido (D-991: a mais alta recebe a mais baixa)
    x0 = 4.5 * PASSO
    for x, y in ((0, 0), (8, 0), (4, -4), (4, 4)):
        m.pilar(x0 + x, y)
    vx1 = m.viga([(x0, 0.0), (x0 + 8.0, 0.0)], 0.19, 0.60)
    vx2 = m.viga([(x0 + 4.0, -4.0), (x0 + 4.0, 4.0)], 0.14, 0.45)
    celulas["D"] = {"o que": "cruzamento em X sem apoio escolhido (19/60 × 14/45)", "vigas": [vx1.nome, vx2.nome]}
    return m.e, celulas


def ficticia() -> tuple[Edificio, dict]:
    m = _Montador("Encontros Ficticia")           # no TQS: EST-ENC-FICTICIA
    celulas = {}
    for k, letra in enumerate("ABC"):
        x0 = k * PASSO
        m.pilar(x0, 0.0)
        m.pilar(x0 + 4.0, 0.0)
        m.viga([(x0, 0.0), (x0 + 4.0, 0.0)], 0.19, 0.50)                                    # viga normal (referência)
    # as vigas de teste: A fictícia com DFS 340 em PF (V904), B normal com DFS 340 em pilares, C fictícia sem DFS
    va = m.viga([(0.0, 2.0), (1.19, 2.0), (1.785, 2.0)], 0.19, 0.30, dfs=3.40)
    m.pilar(PASSO, 2.0)
    m.pilar(PASSO + 1.785, 2.0)
    vb = m.viga([(PASSO, 2.0), (PASSO + 1.785, 2.0)], 0.19, 0.30, dfs=3.40)
    vc = m.viga([(2 * PASSO, 2.0), (2 * PASSO + 1.785, 2.0)], 0.19, 0.30)
    celulas["A"] = {"o que": "fictícia (FIC) 19/30 com DFS 340 nos dois nós, apoios fictícios PF 19×19 nas pontas (V904)",
                    "vigas": [va.nome]}
    celulas["B"] = {"o que": "viga normal 19/30 com DFS 340 em dois pilares (separa o DFS da fictícia)", "vigas": [vb.nome]}
    celulas["C"] = {"o que": "fictícia (FIC) 19/30 sem DFS, PF 19×19 nas pontas (separa a fictícia do DFS)",
                    "vigas": [vc.nome]}
    return m.e, celulas


def degrau() -> tuple[Edificio, dict]:
    m = _Montador("Encontros Degrau")             # no TQS: EST-ENC-DEGRAU
    celulas = {}
    for k, letra in enumerate("AB"):
        y0 = -k * 6.0
        for x in (1.5, 6.4, 11.3):
            m.pilar(x, y0)
        pts = [(0.0, y0), (1.5, y0), (6.4, y0), (11.3, y0)]
        v = m.viga(pts, 0.19, 0.50, g=2.0, q=0.4)                                         # 2,4 tf/m no total
        celulas[letra] = {"o que": ("balanço de 1,50 m à esquerda com 19/30 e DFS 20 (fundo alinhado), vãos 19/50 (V209)"
                                    if letra == "A" else "vão interno (6,40 a 11,30) com 19/30 e DFS 20, resto 19/50"),
                          "vigas": [v.nome]}
    return m.e, celulas


EDIFICIOS = {"EST-ENC-CANTOS": cantos, "EST-ENC-CIRCULAR": circular, "EST-ENC-T": encontro_t,
             "EST-ENC-FICTICIA": ficticia, "EST-ENC-DEGRAU": degrau}

# O que a ida (`estructo.tqs.ida`/`montar_no_tqs.py`) ainda não leva e a ponte faz pela API do TQS, sem editar desenho.
EXTRAS_API = {
    "EST-ENC-FICTICIA": [
        "V7 (célula A): viga FICTÍCIA (FIC), nós de ponta como apoio fictício PF 19×19 com DFS 340 (como a V904 do "
        "Guilherme-Anna: 'EIXO FIC 2 7  PF 0 0 19.00 19.00 0 DFS 340.00 ... N ... PF ...'), sem pilar.",
        "V9 (célula C): viga FICTÍCIA (FIC) sem DFS, pontas em PF 19×19, sem pilar.",
    ],
    "EST-ENC-DEGRAU": [
        "V1 (célula A): «Alterar trecho» no 1º trecho (balanço, x 0 a 1,50): seção 19/30 com DFS 20 (topo 20 cm abaixo, "
        "fundo alinhado com o resto 19/50).",
        "V2 (célula B): «Alterar trecho» no 3º trecho (x 6,40 a 11,30): 19/30 com DFS 20.",
        "Dimensionar e detalhar as vigas no TQS sem mexer no desenho: devolver o DWG de cada viga (pasta VIGAS) e a "
        "tabela de ferros (*_TB.LST ou TABFER), para a thread do degrau (#828).",
    ],
}


def main(argv: list[str]) -> int:
    destino = Path(argv[1]) if len(argv) > 1 else DESTINO
    destino.mkdir(parents=True, exist_ok=True)
    resumo = {}
    for nome, montar in EDIFICIOS.items():
        e, celulas = montar()
        proj = Projeto(obra=Obra(f"Encontros de vigas: {nome}"), edificios=[e])
        alvo = destino / (nome + arquivo.EXTENSAO)
        if alvo.exists():
            alvo.unlink()
        arquivo.salvar(proj, alvo)
        resumo[nome] = {"arquivo": alvo.name, "celulas": celulas, "extras_api": EXTRAS_API.get(nome, []),
                        "pilares": len(e.pilares), "vigas": len(e.pavimentos[1].vigas)}
        print(f"Gravado: {alvo}")
    (destino / "encontros.json").write_text(json.dumps(resumo, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
