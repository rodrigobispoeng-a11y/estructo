"""D-1547 (decisão do Eng. Rodrigo, 10/12/2026): a protendida de planta importada do TQS sem desenho e sem cabos do TQS
fica fora das folhas (OBRA-2 VPROT101/VPROT102, que a entrega não traz); projeto do Estructo não muda."""
from types import SimpleNamespace

from estructo.modelo import elementos as el


def _viga(nome, protensao="Não", armadura=False, cabos=False):
    v = el.Viga(nome)
    v.protensao = protensao
    if armadura:
        v.armadura_tqs = {"barras": [1]}
    if cabos:
        v.protensao_tqs = {"arquivo": "PRO0004E.DXF"}
    return v


def test_planta_do_tqs_sem_desenho_nem_cabos_sai():
    vprot = _viga("V801", "Viga protendida")
    pav = SimpleNamespace(vigas=[_viga("V101", armadura=True), vprot])
    assert el.protendida_fora_da_emissao(vprot, pav)


def test_com_cabos_ou_desenho_do_tqs_fica():
    for v in (_viga("V901", "Viga protendida", cabos=True), _viga("V123", "Viga protendida", armadura=True)):
        pav = SimpleNamespace(vigas=[_viga("V101", armadura=True), v])
        assert not el.protendida_fora_da_emissao(v, pav)


def test_projeto_do_estructo_fica():
    vprot = _viga("V801", "Viga protendida")
    pav = SimpleNamespace(vigas=[_viga("V101"), vprot])
    assert not el.protendida_fora_da_emissao(vprot, pav)
    comum = _viga("V102")
    assert not el.protendida_fora_da_emissao(comum, SimpleNamespace(vigas=[_viga("V101", armadura=True), comum]))
