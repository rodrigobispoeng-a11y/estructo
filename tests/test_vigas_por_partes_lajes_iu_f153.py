"""IU.F153 (20/12/2026, o «depois» do apagar viga no modelador): menos vigas refeitas pela conta por partes (M3).

- laje que muda (abre, fecha, some): só entram as vigas cuja figura chega a 1 cm da caixa dela, as únicas em que um
  ponto de prova de `_faces_rentes_a_laje` pode cair na laje (antes, a caixa inteira com a margem de 1 m);
- viga que só perdeu (ou ganhou) em `apoios` ids de vigas que não existem (apagar com `propagar`) não entra por isso.

Oráculo: a conta inteira (`planta._vigas_da_planta`) depois de cada comando (apagar, mover e apagar laje, com o ajuste
das lajes, desfazer e refazer) no edifício-modelo com cópias lado a lado, e a prova de que a conta saiu por partes.
Nas obras reais, `tools/bench/igual_planta.py` com AJUSTAR=1 (as diferenças que sobram são as mesmas da main)."""
from __future__ import annotations

import pytest

from estructo import planta as pl
from test_planta_por_partes_m3 import _copias_lado_a_lado, _pavimento_cheio
from test_planta_por_partes_ms2 import EXEMPLO


@pytest.fixture()
def obra():
    if not EXEMPLO.exists():
        pytest.skip("edifício-modelo ausente")
    from estructo.modelo import arquivo
    return arquivo.abrir(str(EXEMPLO))


def test_apagar_e_lajes_por_partes_iguais_a_conta_inteira(obra, monkeypatch):
    from estructo.modelo import comandos as cm
    from estructo.modelo.contorno_lajes import ajustar_lajes
    monkeypatch.setenv("ESTRUCTO_CONFERIR_PLANTA", "0")
    ed = obra.edificios[0]
    pav = _pavimento_cheio(ed)
    h = cm.Historico(obra)
    _copias_lado_a_lado(h, ed, pav)
    pl._VIGAS_GUARDADAS.clear()
    tamanhos = []
    original = pl._vigas_da_planta

    def contar(pavimento, pilares, **kw):
        tamanhos.append(len(pavimento.vigas))
        return original(pavimento, pilares, **kw)
    monkeypatch.setattr(pl, "_vigas_da_planta", contar)

    def conferir():
        tamanhos.clear()
        figuras = [f for f in pl.figuras_da_planta(ed, pav.id) if f.camada == "ativo" and f.tipo == "Viga"]
        assert figuras == original(pav, pl._figuras_pilares(ed, pav))
        return list(tamanhos)
    conferir()
    parciais = abertas = n = 0
    for k in range(0, len(pav.vigas), 3):
        viga = pav.vigas[k]
        dif = ajustar_lajes(ed, cm.apagar(ed, [viga.id], propagar=True))
        abertas += any(e.tipo == "Laje" and not e.depois.contorno for e in dif.alterados)
        try:
            h.executar(dif)
        except cm.ComandoRecusado:
            continue
        for passo in (lambda: None, h.desfazer, h.refazer, h.desfazer):
            passo()
            partes = conferir()
            n += 1
            parciais += bool(partes) and partes[0] < len(pav.vigas)
    for laje in list(pav.lajes)[:6]:
        h.executar(cm.apagar(ed, [laje.id]))
        partes = conferir()
        parciais += bool(partes) and partes[0] < len(pav.vigas)
        h.desfazer()
        conferir()
        n += 2
    assert abertas and n > 20 and parciais >= n // 3


def test_so_apoios_de_vigas_que_nao_existem():
    from estructo.modelo.assinaturas import assinatura
    from estructo.modelo.elementos import Viga
    a = Viga(id="a", nome="V1", b=0.14, h=0.4, pontos=[(0.0, 0.0), (5.0, 0.0)], apoios=["x", "b"])
    sem_x = Viga(id="a", nome="V1", b=0.14, h=0.4, pontos=[(0.0, 0.0), (5.0, 0.0)], apoios=["b"])
    sem_b = Viga(id="a", nome="V1", b=0.14, h=0.4, pontos=[(0.0, 0.0), (5.0, 0.0)], apoios=["x"])
    outra = Viga(id="a", nome="V1", b=0.20, h=0.4, pontos=[(0.0, 0.0), (5.0, 0.0)], apoios=["b"])
    existentes = {"a": 1, "b": 1}
    f = pl._so_apoios_de_vigas_que_nao_existem
    assert f(assinatura(a), assinatura(sem_x), existentes)                  # «x» não existe mais: não pesa
    assert not f(assinatura(a), assinatura(sem_b), existentes)              # «b» existe: a escolha mudou
    assert not f(assinatura(a), assinatura(outra), existentes)              # mudou a largura também
    assert not f(None, assinatura(sem_x), existentes)


def test_vigas_que_tocam_a_caixa_da_laje():
    def fig(ident, x0):
        return pl.Figura(ident, "Viga", ident, (((x0, 0.0), (x0 + 0.2, 0.0), (x0 + 0.2, 5.0), (x0, 5.0)),))
    figuras = {"perto": fig("perto", 4.0 + 0.009), "longe": fig("longe", 4.0 + 0.5)}
    caixas = {"perto": (4.0, 0.0, 4.2, 5.0), "longe": (4.5, 0.0, 4.7, 5.0), "nova": (9.0, 0.0, 9.2, 5.0)}
    assert pl._vigas_que_tocam(figuras, caixas, (0.0, 0.0, 4.0, 5.0)) == {"perto", "nova"}
