"""T.1b (D-793): pilar que nasce sobre outro pilar que morre na mesma planta (Guilherme-Anna: P204 sobre o P4, P206
sobre o P13, seções sobrepostas com os centros 5 a 10 cm afastados). Antes, a grelha punha os dois como apoio e o nó do
de cima ficava sem barra (K3-NO-SOLTO, erro grave). Hipótese: a planta apoia só no pilar de baixo (o que chega a ela);
o de cima é a continuação dele, com aviso. Oráculo: contagem de apoios e diagnósticos, à mão.

Caso: Fundação (0), Térreo (3) e Cobertura (6); P1 a P4 de 20 × 20 nos cantos de 3,0 × 2,4, da fundação à cobertura;
V1 de (0; 0) a (3; 0) no Térreo. PA (20 × 20) em (1,50; 0) da fundação ao Térreo; PB (20 × 20) em (1,55; 0,05), do
Térreo à cobertura, nascendo em «Pilar, sapata, …» (as seções se sobrepõem: o centro de um dentro do outro). No
Térreo, a V1 apoia em P1, P2 e PA (P3 e P4 ficam sem viga nem laje nesta planta), nenhum apoio do PB.
"""
from estructo.modelo import Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from tests.test_grelha_pavimento import _gerar, _pilar


def _caso(onde=(1.55, 0.05)):
    ed = Edificio("Sobre pilar", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                            Pavimento("Térreo", 3.0, 3.0, "Térreo"),
                                                            Pavimento("Cobertura", 6.0, 3.0, "Cobertura")])
    proj = Projeto(edificios=[ed])
    fund, ter, cob = ed.pavimentos
    for i, (x, y) in enumerate(((0.0, 0.0), (3.0, 0.0), (3.0, 2.4), (0.0, 2.4)), start=1):
        _pilar(ed, f"P{i}", x, y, fund, cob)
    _pilar(ed, "PA", 1.50, 0.0, fund, ter)
    pb = _pilar(ed, "PB", *onde, ter, cob)
    pb.nasce_em = el.APOIOS_PILAR[3]
    for pav in (ter, cob):
        pav.vigas.append(el.Viga(f"V1{pav.nome[0]}", b=0.20, h=0.50, pontos=[(0.0, 0.0), (3.0, 0.0)]))
    return proj, ed, ter, pb


def _apoiados(s, ed):
    nomes = {p.id: p.nome for p in ed.pilares}
    return sorted({nomes[o.elemento_id] for v in s.vinculos for o in v.origem if o.elemento_id in nomes})


def test_apoia_so_no_pilar_de_baixo():
    proj, ed, ter, pb = _caso()
    s = _gerar(proj, ed, ter)
    assert [d.codigo for d in s.erros] == []
    assert _apoiados(s, ed) == ["P1", "P2", "PA"]
    aviso = next(d for d in s.diagnosticos if d.codigo == "K3-SOBRE-PILAR")
    assert aviso.elemento_id == pb.id and "PA" in aviso.mensagem


def test_sem_sobreposicao_continua_apoio():
    """PB em (2,2; 0), na V1 e longe do PA (seções separadas): segue como antes, apoio próprio na planta."""
    proj, ed, ter, _pb = _caso(onde=(2.2, 0.0))
    s = _gerar(proj, ed, ter)
    assert "K3-SOBRE-PILAR" not in {d.codigo for d in s.diagnosticos}
    assert "PB" in _apoiados(s, ed)


def test_so_encostado_continua_apoio():
    """PB em (1,70; 0): as seções só se tocam na face x = 1,60 (pilares justapostos): apoio próprio."""
    proj, ed, ter, _pb = _caso(onde=(1.70, 0.0))
    s = _gerar(proj, ed, ter)
    assert "K3-SOBRE-PILAR" not in {d.codigo for d in s.diagnosticos}
    assert "PB" in _apoiados(s, ed)


def test_vinculado_no_solo_continua_apoio():
    """Só o «Pilar, sapata, …» é continuação; vinculado no solo sobreposto fica com o apoio dele."""
    proj, ed, ter, pb = _caso()
    pb.nasce_em = el.APOIOS_PILAR[0]
    s = _gerar(proj, ed, ter)
    assert "K3-SOBRE-PILAR" not in {d.codigo for d in s.diagnosticos}
