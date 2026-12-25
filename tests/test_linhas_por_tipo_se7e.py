"""SE.7e: a linha das tabelas separada para sapatas, tubulões e estacas, e a de Aoki e Velloso na capacidade de carga. O oráculo é a conta à mão com o
K, o α, o F1 e o F2 das tabelas, e o edifício com o solo trocado na camada."""
import json
import math

import pytest

from estructo.analitico import molas_blocos as mbl
from estructo.fundacoes import kv_nspt
from estructo.fundacoes.estacas.fundacalc import parametros as pm
from estructo.fundacoes.interacao import bases, capacidade, padrao, perfis, profundas, tabelas
from estructo.fundacoes.interacao.fonte import Fonte
from estructo.modelo import arquivo, comandos
from estructo.modelo.comandos_modelador import definir_linha_da_camada
from estructo.modelo.sondagens import CamadaSolo
from tests.test_portico_blocos_vizinhos_se3d import TIPO, edificio, furo

KGF_CM2 = 98.0665                                                   # kPa


def perfil(linhas=None, solo="Areia", n=10):
    f = furo("SP-01", 1.0, n)
    f.camadas = [CamadaSolo(0.0, 20.0, solo, solo, dict(linhas or {}))]
    [p] = perfis.do_edificio(edificio([f])[0])
    return p


@pytest.mark.parametrize("linha, k, alfa", [("", 1.00, 0.014), ("Argila siltosa", 0.22, 0.040), ("Silte arenoso", 0.55, 0.022)])
def test_aoki_e_velloso_a_mao(linha, k, alfa):
    """N = 10 em areia, ø40 com 8,5 m: PL = π·0,40·8,5·α·K·N/F2 e PP = π·0,40²/4·K·N/F1 (Aoki e Velloso, 1975), K em MPa; FS 2. Na hélice a
    ponta não passa do atrito (NBR 6122:2022, 8.2.1.2)."""
    p = perfil({"estaca.capacidade": linha} if linha else None)
    f1, f2 = padrao.F1_F2[TIPO]
    lateral = math.pi * 0.40 * 8.5 * alfa * k * 1000.0 * 10 / f2
    ponta = min(math.pi * 0.40 ** 2 / 4.0 * k * 1000.0 * 10 / f1, lateral)
    cap = capacidade.estaca(p, TIPO, 0.40, 1.5, 8.5)
    assert (cap.atrito, cap.ponta, cap.solo) == pytest.approx((lateral, ponta, (lateral + ponta) / 2.0), rel=1e-6)
    f = Fonte(p, TIPO, 0.40, 1.5, 8.5)
    assert (f.lateral, f.resistencia) == pytest.approx((lateral, lateral + ponta), rel=1e-6)


def test_capacidade_nao_muda_o_solo_das_molas():
    """A linha de Aoki e Velloso deixa o n_h e o E no solo da camada; a capacidade é a do furo com esse solo, sem linha nenhuma."""
    fixada, comum, outra = perfil({"estaca.capacidade": "Argila siltosa"}), perfil(), perfil(solo="Argila siltosa")
    a, b, c = (Fonte(p, TIPO, 0.40, 1.5, 8.5) for p in (fixada, comum, outra))
    assert (a.lateral, a.resistencia) == pytest.approx((c.lateral, c.resistencia))
    assert a.coeficiente_horizontal(2.0, 3.0) == b.coeficiente_horizontal(2.0, 3.0) != c.coeficiente_horizontal(2.0, 3.0)
    assert a.subcamadas(10.0, 12.0).tolist() == b.subcamadas(10.0, 12.0).tolist()


def test_carga_da_estaca_no_edificio():
    """No bloco do edifício a carga admissível da estaca, que dá as molas, segue a linha."""
    def carga(linhas, solo="Areia"):
        f = furo("SP-01", 1.0, 10)
        f.camadas = [CamadaSolo(0.0, 20.0, solo, solo, linhas)]
        ed, projeto = edificio([f])
        return mbl._estacas(projeto, ed, ed.pavimentos[0], ed.pavimentos[0].blocos[0]).carga
    assert carga({"estaca.capacidade": "Argila siltosa"}) == pytest.approx(carga({}, "Argila siltosa"))
    assert carga({"sapata.tensao": "Argila mole", "tubulao.horizontal": "Argila mole"}) == carga({})


def test_cada_tipo_com_a_linha_dele():
    """A mesma camada com linhas diferentes: a sapata na areia compacta (σ₀ = 4), a base do tubulão de mesma área na areia muito compacta (σ₀ = 5) e o
    n_h da estaca, de 650 tf/m⁴, diferente do do fuste do tubulão, de 300."""
    p = perfil({"sapata.tensao": "Areia compacta", "tubulao.tensao": "Areia muito compacta", "estaca.horizontal": "Areia compacta",
                "tubulao.horizontal": "Areia pouco compacta"})
    sapata = bases.solo(bases.Base("S", 0.0, 0.0, 0.0, 2.0, 2.0), [p])
    d = 2.0 * math.sqrt(4.0 / math.pi)                              # círculo de 4 m²: o quadrado de 2 m, fator 1
    tubulao = bases.solo(bases.Base.circular("T", 0.0, 0.0, 0.0, d), [p])
    assert (sapata.kv, tubulao.kv) == pytest.approx((kv_nspt.kv_tabela(4.0 * KGF_CM2), kv_nspt.kv_tabela(5.0 * KGF_CM2)))
    fuste = profundas.tubulao(p, 0.80, d, 0.0, 6.0)
    assert fuste.nos[-1].kz == pytest.approx(kv_nspt.kv_tabela(5.0 * KGF_CM2) * 4.0)
    [no] = [no for no in fuste.nos if no.z == pytest.approx(3.0)]
    passo = fuste.nos[1].z - fuste.nos[0].z
    assert no.kh == pytest.approx(300.0 * 9.80665 * 3.0 * 0.80 * passo)
    assert Fonte(p, TIPO, 0.40, 1.5, 8.5).coeficiente_horizontal(2.0, 3.0) == pytest.approx(650.0 * 9.80665 * 3.0)


def test_modulo_por_tipo():
    """E = 900 kgf/cm² só na sapata: o recalque dela cai na razão 500/900 e o da base do tubulão e o meio da estaca ficam."""
    p, q = perfil({"sapata.modulo": "Areia muito compacta"}), perfil()
    sapata, tubulao = bases.Base("S", 0.0, 0.0, 0.0, 2.0, 2.0), bases.Base.circular("T", 0.0, 0.0, 0.0, 2.0)
    assert bases.solo(sapata, [p]).meios[0].medio == pytest.approx(bases.solo(sapata, [q]).meios[0].medio * 5.0 / 9.0)
    assert bases.solo(tubulao, [p]).meios[0].medio == bases.solo(tubulao, [q]).meios[0].medio
    assert Fonte(p, TIPO, 0.40, 1.5, 8.5).subcamadas(10.0, 12.0).tolist() == Fonte(q, TIPO, 0.40, 1.5, 8.5).subcamadas(10.0, 12.0).tolist()


def test_rocha_sem_linha_de_aoki():
    ed, _projeto = edificio([furo("SP-01", 1.0, 10)])
    s = ed.pavimentos[0].sondagens[0]
    s.camadas = [CamadaSolo(0.0, 20.0, "", pm.ROCHA_ALTERADA)]
    with pytest.raises(comandos.ComandoRecusado, match="rocha"):
        definir_linha_da_camada(ed, s.id, 0, "estaca.capacidade", "Areia")
    definir_linha_da_camada(ed, s.id, 0, "estaca.horizontal", "Areia compacta")
    assert tabelas.camada(0.0, 5.0, pm.ROCHA_SA, {"estaca.capacidade": "Areia"}) == tabelas.camada(0.0, 5.0, pm.ROCHA_SA)


def test_arquivo_gravado_antes_da_separacao(tmp_path):
    """A linha gravada sem o tipo valia para todos: na abertura passa para cada tipo que tem a grandeza, e o cálculo é o mesmo."""
    ed, projeto = edificio([furo("SP-01", 1.0, 10)])
    ed.pavimentos[0].sondagens[0].camadas[0].linhas = {"horizontal": "Areia compacta"}
    caminho = tmp_path / "antes.estr"
    arquivo.salvar(projeto, caminho)
    volta = arquivo.abrir(caminho).edificios[0].pavimentos[0].sondagens[0]
    assert volta.camadas[0].linhas == {"tubulao.horizontal": "Areia compacta", "estaca.horizontal": "Areia compacta"}
    assert tabelas.separadas({"tensao": "Rocha sã"}) == {"sapata.tensao": "Rocha sã", "tubulao.tensao": "Rocha sã"}
    assert json.dumps(tabelas.separadas(volta.camadas[0].linhas)) == json.dumps(volta.camadas[0].linhas)
