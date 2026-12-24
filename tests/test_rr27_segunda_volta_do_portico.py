"""RR.27 (16/12/2026, desempenho do global): a 2ª volta do pórtico (D-2335) parte do pórtico carregado e com o
hiperestático da 1ª e reaproveita, no contexto do global, o hiperestático e os giros das grelhas e a transferência das
grelhas que a normal do pórtico não muda. Sem oráculo novo: as mesmas contas guardadas; o pórtico é o mesmo (hash) do
que refaz tudo, e as contas guardadas rodam uma vez só."""
import pytest

from estructo.analitico import cargas, grelha, transferencia
from estructo.aplicacoes import pilares_do_modelo as pm
from tests.test_grelha_cobertura_obra2_vi10b3l import _transicao

pytestmark = pytest.mark.usefixtures("viga_apoiada_rotula_antes_d2302", "ponta_equivalente_antes_d2303")


def test_segunda_volta_reaproveita_e_da_o_mesmo_portico(monkeypatch):
    proj, ed, *_ = _transicao()
    assert pm._normal_na_transferencia(proj, ed)
    sem_guardar = pm.portico_resolvido(proj, ed, "teste", extras=False)       # fora do global: tudo de novo
    contas = {"carregar": 0, "giros": 0, "hiperestatico": 0}
    for mod, nome, rotulo in ((cargas, "carregar_portico", "carregar"), (transferencia, "_giros_da_laje", "giros"),
                              (transferencia, "_com_hiperestatico", "hiperestatico")):
        original = getattr(mod, nome)

        def contado(*a, _o=original, _r=rotulo, **kw):
            contas[_r] += 1
            return _o(*a, **kw)
        monkeypatch.setattr(mod, nome, contado)
    with grelha.mesas_guardadas():
        guardado = pm.portico_resolvido(proj, ed, "teste", extras=False)
    assert contas == {"carregar": 1, "giros": 1, "hiperestatico": 1}
    assert guardado[0].hash == sem_guardar[0].hash
    assert list(guardado[3]) == list(sem_guardar[3])


def test_modelo_vi_nao_tem_segunda_volta():
    """PG.60 (24/12/2026): no Modelo VI o pilar que nasce em viga já está no pórtico com as lajes; a transferência não usa
    a normal da 1ª volta. O pórtico remontado com normais quaisquer é o mesmo (hash), e por isso há uma volta só."""
    proj, ed, _piso, _cob, p3, _vt = _transicao()
    ed.modelo_estrutural = "VI"
    carregado = {}
    primeira = pm.montar_volta(proj, ed, "teste", False, None, carregado=carregado)
    segunda = pm.montar_volta(proj, ed, "teste", False, {p3.id: {"PP": 123.0, "Permanente": 45.0}}, carregado=carregado)
    assert any(d.codigo == "VI-LAJES-NO-PORTICO" for d in primeira[0].diagnosticos)
    assert segunda[0].hash == primeira[0].hash and segunda[2] == primeira[2]
    assert not pm._normal_na_transferencia(proj, ed)
