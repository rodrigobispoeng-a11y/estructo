"""FR.4c (procedimento França 9504, D-1166): sobre a viga de desnível o negativo de continuidade vira duas barras,
uma de cada laje, com ≥ ℓx/4 para dentro dela e ancorada na viga (dobra para baixo dentro da viga).

Oráculo à mão (`armar_continuidade_desnivel`): duas lajes com eixos em x de 0 a 4 e de 4 a 8, y de 0 a 2,5
(ℓx = 2,50 m), h = 10 cm, c = 2 cm; viga comum em x = 4, b = 20 cm, cobrimento da viga 2,5 cm; φ6,3 c/15.
- reta além da face: máx(0,25 · máx(2,50; 2,50); 2,50/4) = 0,625 m;
- dobra no vão: h − 2c = 6 cm; trecho horizontal dentro da viga: b − c_viga = 0,175 m;
- ℓb = 0,30 m: resto 0,125 m = 13 cm < 15 cm (mínimo da dobra na viga) → dobra na viga 15;
  reta = 0,075 + 0,10 + 0,625 = 0,80 m = 80 cm; C = 15 + 80 + 6 = 101 → submúltiplo 120 → reta 99;
  laje de baixo em x (lado x1): fim fixo em 4 + 0,075 = 4,075, início 4,075 − 0,99 = 3,085;
  laje de cima em x (lado x0): início fixo em 4 − 0,075 = 3,925, fim 3,925 + 0,99 = 4,915;
- trechos na ordem da coordenada: [6, 99, 15] na laje de baixo em x, [15, 99, 6] na de cima;
- ℓb = 0,50 m: resto 0,325 m = 33 cm → dobra na viga 33; C = 33 + 80 + 6 = 119 → 120 → reta 81.
"""
from types import SimpleNamespace

import pytest

from estructo.lajes import armacao as am
from estructo.lajes import dimensionamento as dm


class _Painel:
    def __init__(self, x0, x1):
        self.x0, self.x1, self.y0, self.y1 = x0, x1, 0.0, 2.5
        self.lx, self.h = 2.5, 0.10
        viga = SimpleNamespace(b=0.20, cobrimento=0.025)
        self.apoios = {k: viga for k in ("x0", "x1", "y0", "y1")}

    def faces(self, d):
        return (self.x0 + 0.1, self.x1 - 0.1) if d == "x" else (self.y0 + 0.1, self.y1 - 0.1)

    def eixos(self, d):
        return (self.x0, self.x1) if d == "x" else (self.y0, self.y1)


def _cam():
    return SimpleNamespace(direcao="x", espacamento=0.15, bitola=6.3, papel=dm.NEGATIVA_CONTINUIDADE,
                           face=dm.SUPERIOR)


def test_duas_barras_ancoradas_na_viga():
    a, b = am.armar_continuidade_desnivel(_Painel(0, 4), "x1", _Painel(4, 8), (_cam(), _cam()), 0.02, (0.30, 0.30), 15)
    assert a.trechos == [6, 99, 15] and b.trechos == [15, 99, 6]       # ordem da coordenada
    (fa,), (fb,) = a.faixas, b.faixas
    assert [p[0] for p in fa.eixo] == pytest.approx([3.085, 4.075])
    assert [p[0] for p in fb.eixo] == pytest.approx([3.925, 4.915])
    assert (fa.lado, fb.lado) == ("x1", "x0")
    assert all(p.papel == dm.NEGATIVA_CONTINUIDADE and p.face == dm.SUPERIOR for p in (a, b))


def test_ancoragem_longa_desce_na_viga():
    a, b = am.armar_continuidade_desnivel(_Painel(0, 4), "x1", _Painel(4, 8), (_cam(), _cam()), 0.02, (0.50, 0.50), 15)
    assert a.trechos == [6, 81, 33] and b.trechos == [33, 81, 6]


# --- no processamento do pavimento (edifício-exemplo, Térreo: L1 com L2 na V2 e com L3 na V5) ------------------------
@pytest.fixture(scope="module")
def _exemplo():
    from estructo.modelo import arquivo
    return arquivo.abrir("exemplos/Edificio-exemplo-completo" + arquivo.EXTENSAO)


def _continuidades_da_l1(p, rebaixo, criterios=()):
    import copy

    from estructo.lajes import processamento as lp
    from estructo.modelo import Criterio
    p = copy.deepcopy(p)
    e = p.edificios[0]
    ter = next(x for x in e.pavimentos if x.nome == "Térreo")
    l1 = next(x for x in ter.lajes if x.nome == "L1")
    l1.rebaixo = rebaixo
    for chave, valor in criterios:
        p.criterios.append(Criterio(chave, valor, "edifício", e.id))
    r = lp.processar_pavimento(p, e, ter.id).lajes[l1.id]
    assert r.ok, r.erro
    return [q for q in r.armacao.posicoes if q.papel == dm.NEGATIVA_CONTINUIDADE], r.avisos


def test_sem_desnivel_uma_barra_por_viga(_exemplo):
    pos, avisos = _continuidades_da_l1(_exemplo, 0.0)
    assert len(pos) == 2 and not [a for a in avisos if "desnível" in a]


def test_l1_rebaixada_duas_barras_por_viga(_exemplo):
    pos, avisos = _continuidades_da_l1(_exemplo, 0.10)
    assert len(pos) == 4                                   # V2 e V5, duas barras cada
    assert len([a for a in avisos if "negativo em duas barras ancoradas" in a]) == 2
    assert all(max(q.trechos[0], q.trechos[2]) >= 15 for q in pos)     # dobra na viga


@pytest.mark.parametrize("criterios", [(("lajes_desnivel_negativo_separado", False),),
                                       (("lajes_desnivel_negativo_minimo", 0.15),)])
def test_criterio_desligado_ou_desnivel_pequeno(_exemplo, criterios):
    pos, _avisos = _continuidades_da_l1(_exemplo, 0.10, criterios)
    assert len(pos) == 2


def test_faixa_editada_nao_refaz_a_barra_reta(_exemplo):
    """Revisor (RV FR.4c1): faixa editada sobre a viga de desnível (V2, chave y1 da L1) refazia uma barra reta sobre o
    degrau; agora fica o detalhe das duas barras, com aviso."""
    import copy

    from estructo.lajes import processamento as lp
    p = copy.deepcopy(_exemplo)
    e = p.edificios[0]
    ter = next(x for x in e.pavimentos if x.nome == "Térreo")
    l1 = next(x for x in ter.lajes if x.nome == "L1")
    l1.rebaixo = 0.10
    l1.faixas_editadas = [dict(chave="y1", a0=3.675, a1=6.3, t0=0.1375, t1=2.0),
                          dict(chave="y1", a0=3.675, a1=6.3, t0=2.0, t1=4.3625)]
    r = lp.processar_pavimento(p, e, ter.id).lajes[l1.id]
    na_v2 = [q for q in r.armacao.posicoes if q.papel == dm.NEGATIVA_CONTINUIDADE
             and any(f.chave == "y1" for f in q.faixas)]
    assert len(na_v2) == 2
    assert any("faixa editada ou homogeneizada y1 sobre a viga de desnível não aplicada" in a for a in r.avisos)


def test_memoria_diz_que_sao_duas_barras(_exemplo):
    import copy

    from estructo.lajes import memoria as mm
    from estructo.lajes import processamento as lp
    p = copy.deepcopy(_exemplo)
    e = p.edificios[0]
    ter = next(x for x in e.pavimentos if x.nome == "Térreo")
    l1 = next(x for x in ter.lajes if x.nome == "L1")
    l1.rebaixo = 0.10
    res = lp.processar_pavimento(p, e, ter.id)
    linhas = [ln for it in mm.memoria_laje(res.lajes[l1.id], vizinhas=res.lajes) for ln in it.linhas]
    assert sum("viga de desnível: o negativo são duas barras" in ln for ln in linhas) == 2      # V2 e V5


def test_lb_na_viga_em_ma_aderencia(_exemplo, monkeypatch):
    """Revisor (RV FR.4c1): a barra fica no topo da viga, zona de má aderência (NBR 6118:2023, 9.3.1, η1 = 0,7): o
    ℓb,nec da dobra na viga é pedido com boa_aderencia = False (o motor de ancoragem tem os oráculos próprios)."""
    from estructo.concreto import ancoragem as anc
    chamadas = []
    original = anc.lb_nec

    def espia(*a, **k):
        chamadas.append(a[5] if len(a) > 5 else k.get("boa_aderencia", True))
        return original(*a, **k)
    monkeypatch.setattr(anc, "lb_nec", espia)
    _continuidades_da_l1(_exemplo, 0.0)
    assert False not in chamadas                         # sem desnível nada é pedido em má aderência
    n_sem = len(chamadas)
    _continuidades_da_l1(_exemplo, 0.10)
    assert chamadas[n_sem:].count(False) == 4            # a dobra das duas barras nas vigas de desnível V2 e V5 (D-4170)


def test_dobra_que_passa_do_fundo_da_viga_avisa(_exemplo):
    """Revisor (RV FR.4c1), à mão: V2 com h = 25 cm, topo no nível da planta (dfs 0), cobrimento da viga 3 cm.
    Espaço da dobra = 25 − 2·3 − topo da laje: L1 rebaixada 10 cm → 9 cm < 15 cm (aviso); L2 → 19 cm (sem aviso)."""
    import copy

    from estructo.lajes import processamento as lp
    p = copy.deepcopy(_exemplo)
    e = p.edificios[0]
    ter = next(x for x in e.pavimentos if x.nome == "Térreo")
    v2 = next(v for v in ter.vigas if v.nome == "V2")
    v2.h = 0.25
    l1 = next(x for x in ter.lajes if x.nome == "L1")
    l1.rebaixo = 0.10
    r = lp.processar_pavimento(p, e, ter.id).lajes[l1.id]
    fundo = [a for a in r.avisos if "passa do fundo" in a]
    assert len(fundo) == 1
    assert "negativo de L1 na viga V2" in fundo[0] and "(9 cm livres)" in fundo[0]
