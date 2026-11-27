# P.6c10 (17/11/2026): `tests/geometria_antiga_estacas.py` do MuroCalc, imports trocados; sem o canto do detalhamento.
"""Geometria das estacas ANTERIOR ao item 8.34a, fixada nos testes cujos oráculos à mão dependem dela.

O item 8.34a (decisão do engenheiro de 2026-10-28, docs/DUVIDAS.md D-148) tornou os eixos das duas
linhas DERIVADOS (x_front = Ø/2 + 0,10; x_back = B − Ø/2 − 0,10). Vários oráculos à mão das Fases 6
e 7 (bloco sobre estacas, detalhamento, DXF, IFC/3D, memória) foram escritos com eixos INFORMADOS
que essa regra não produz junto com o mesmo Ø (ex.: Ø 0,40 com x 0,40/1,60 em B 2,00; caso próprio
Ø 0,35 com x 0,30/1,10 em B 1,40). Para manter esses oráculos INTACTOS (CLAUDE.md: nunca ajustar o
oráculo), os testes desses módulos usam `fixar(monkeypatch)`: `murocalc.estacas.eixos_estacas` passa a
devolver os x GRAVADOS no bloco `piles` (o comportamento de antes do 8.34a), só no teste. Os x
gravados vêm do próprio teste (`pl.update(x_front=…, x_back=…)`); sem eles vale a regra nova.

O que muda com a regra nova está testado à parte, com oráculo à mão, em
tests/test_estacas_geometria_834a.py.
"""
from estructo.fundacoes.muros.motor import estacas as EST
from estructo.fundacoes.muros.motor import trecho as P

DIAMETRO_ANTIGO = 0.40       # Ø de `new_piles()` antes do 8.34a


def fixar(monkeypatch):
    """Faz `estacas.geometria_estacas` usar os x_front/x_back gravados (geometria do 6.3a) e
    `project.new_piles()` voltar ao de então (Ø 0,40, x 0,40/1,60, sem `informar`; o padrão do 8.34a
    é Ø 0,30 com os eixos derivados) e o canto entre trechos voltar a 3Ø (D-57; hoje 2,5·Ø)."""
    real = EST.geometria_estacas
    novo = P.new_piles

    def new_piles_antigo():
        pl = novo()
        pl.update(diameter=DIAMETRO_ANTIGO, x_front=0.40, x_back=1.60)    # padrões do 6.3a
        pl.pop('informar')
        return pl

    monkeypatch.setattr(P, 'new_piles', new_piles_antigo)
    # distância mínima entre estacas de trechos vizinhos no canto (D-57): 3Ø antes da decisão de
    # 03:25Z (D-148: 2,5·Ø) — as estações dos oráculos de canto foram contadas com 3Ø
    # (o `detalhamento` do app, com o canto entre trechos, não veio para o Estructo)

    def antiga(pl, B):
        xs = (pl.get('x_front'), pl.get('x_back'))
        if any(not isinstance(x, (int, float)) or isinstance(x, bool) for x in xs):
            return real(pl, B)
        orig = EST.eixos_estacas
        try:
            EST.eixos_estacas = lambda D, B_: (float(xs[0]), float(xs[1]))
            return real(pl, B)
        finally:
            EST.eixos_estacas = orig

    monkeypatch.setattr(EST, 'geometria_estacas', antiga)
