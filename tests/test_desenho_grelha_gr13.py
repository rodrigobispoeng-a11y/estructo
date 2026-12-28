"""GR.13: o rótulo «C…» da carga do pilar que nasce em viga no desenho da grelha, como no GRE0003.DWG do TQS.

Oráculo: o GRE0003.DWG da Transição da obra-padrão (TQS V25, rodada de 13/12/2026, só leitura; os valores medidos estão
escritos aqui). O P16 nasce na V5 no nó (7,5; 5,0); o TQS escreve, no nível 11, h .05, horizontais:
«C34.50» em (7,6; 5,075), «C22.82(2)» em (7,6; 5,2), «C4.62(3)» em (7,6; 5,2625) e «C6.92(4)» em (7,6; 5,325); no
nível 12, para cada rótulo, a linha (7,5; y + .0625)→(7,5; y) e a seta (7,5; y)→(7,5 ∓ .0083; y + .05). Sem $CE.
Aqui os casos 2 a 4 têm os valores do TQS e o caso 1 é a soma: 22,82 + 4,62 + 6,92 = 34,36 (o TQS escreve a carga
estimada antes do pórtico; o cálculo do Estructo usa a soma, D-2335).
"""
import math
from types import SimpleNamespace

from estructo.analitico import contrato as ct
from estructo.analitico import desenho_grelha as dg
from estructo.analitico import pilares_nascendo as pn

from test_desenho_grelha_gr3 import VIGA, _barra, _r

CASOS = [SimpleNamespace(id="PP"), SimpleNamespace(id="PERM"), SimpleNamespace(id="ACID")]


def _snap(origem_motivo="pilar_nascendo"):
    nos = [SimpleNamespace(id="A", x=5.0, y=5.0), SimpleNamespace(id="B", x=10.0, y=5.0)]
    origem = (ct.OrigemAnalitica("p16", 0, "carga", None, 1, 1, origem_motivo),)
    conc = [ct.CargaConcentrada(f"c{c}", c, "b5", 2.5, (0.0, 0.0, -v * dg.TF), (0.0, 0.0, 0.0), origem)
            for c, v in (("PP", 22.82), ("PERM", 4.62), ("ACID", 6.92))]
    return SimpleNamespace(nos=nos, secoes=[VIGA], barras=[_barra("b5", "A", "B")], casos=CASOS, cargas=[],
                           vinculos=[], cargas_concentradas=conc)


def test_rotulo_c_do_pilar_que_nasce_na_viga_como_o_p16():
    assert dg.MOTIVO_PILAR_NASCENDO == pn.MOTIVO
    d = dg.montar(_snap())
    textos = sorted((t.texto, _r(t.p), t.altura, round(math.degrees(t.angulo))) for t in d.textos
                    if t.texto.startswith("C"))
    assert textos == sorted([("C34.36", (7.6, 5.075), 0.05, 0), ("C22.82(2)", (7.6, 5.2), 0.05, 0),
                             ("C4.62(3)", (7.6, 5.2625), 0.05, 0), ("C6.92(4)", (7.6, 5.325), 0.05, 0)])
    assert all(t.nivel == dg.N_CARGA_VIGA for t in d.textos if t.texto.startswith("C"))
    linhas = {(_r(ln.a), _r(ln.b)) for ln in d.linhas if ln.nivel == dg.N_CHAMADA}
    esperado = set()
    for y in (5.075, 5.2, 5.2625, 5.325):
        esperado |= {((7.5, round(y + 0.0625, 4)), (7.5, y)), ((7.5, y), (7.4917, round(y + 0.05, 4))),
                     ((7.5, y), (7.5083, round(y + 0.05, 4)))}
    assert linhas == esperado
    assert not d.elipses and not any(t.nivel == dg.N_CONCENTRADA for t in d.textos)      # sem o $CE


def test_outra_carga_concentrada_continua_com_o_ce():
    d = dg.montar(_snap("cargas_lancadas"))
    assert not any(t.nivel == dg.N_CARGA_VIGA for t in d.textos)
    assert sorted(t.texto for t in d.textos if t.nivel == dg.N_CONCENTRADA) == \
        ["CE34.36", "a2CE22.82", "a3CE4.62", "a4CE6.92"]


def test_desenho_junta_so_as_cargas_dos_pilares_nascendo(monkeypatch):
    """A grelha do global entra só com as cargas do pilar que nasce na viga (as outras ficam as da grelha do desenho)."""
    base = _snap()
    sem = SimpleNamespace(**{**vars(base), "cargas_concentradas": ()})
    outra = ct.CargaConcentrada("x", "PP", "b5", 1.0, (0.0, 0.0, -1.0), (0.0, 0.0, 0.0),
                                (ct.OrigemAnalitica("h", 0, "carga", None, 1, 1, "hiperestatico"),))
    glob = SimpleNamespace(cargas_concentradas=(*base.cargas_concentradas, outra))
    monkeypatch.setattr(pn, "nascendo_na_planta", lambda *_a, **_k: ["p16"])
    monkeypatch.setattr(pn, "tirantes_na_planta", lambda *_a, **_k: [])
    monkeypatch.setattr(dg, "replace", lambda s, **k: SimpleNamespace(**{**vars(s), **k}))
    junto = dg.com_pilares_nascendo(None, None, sem, "T", 1, glob)
    assert [c.id for c in junto.cargas_concentradas] == ["cPP", "cPERM", "cACID"]
    monkeypatch.setattr(pn, "nascendo_na_planta", lambda *_a, **_k: [])
    assert dg.com_pilares_nascendo(None, None, sem, "T", 1, glob) is sem
