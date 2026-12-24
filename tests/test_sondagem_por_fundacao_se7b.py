"""SE.7b: a sondagem de cada fundação e a linha das tabelas de coeficientes de cada camada. O oráculo da escolha é o edifício que só tem o furo escolhido;
o das linhas, a conta à mão com o valor da tabela."""
import math

import pytest

from estructo.analitico import molas_blocos as mbl
from estructo.analitico import molas_tubuloes as mtb
from estructo.analitico import portico
from estructo.fundacoes import kv_nspt
from estructo.fundacoes.interacao import bases, padrao, perfis, tabelas
from estructo.fundacoes.interacao.fonte import Fonte
from estructo.modelo import arquivo, comandos, revisoes, validar
from estructo.modelo.sondagens import CamadaSolo, da_fundacao
from tests.test_portico_blocos_vizinhos_se3d import TIPO, edificio, furo, kz
from tests.test_portico_molas_dos_blocos_p12e6 import _avisos
from tests.test_tubulao_interacao_se6b2 import edificio as com_tubulao

KGF_CM2 = 98.0665                                                   # kPa


def tres():
    return [furo("SP-01", 1.0, 10), furo("SP-02", -3.0, 20), furo("SP-03", 6.0, 12)]


def com_linhas(f, **linhas):
    """`linhas`: grandeza=linha, a mesma nos três tipos de fundação."""
    f.camadas = [CamadaSolo(0.0, 20.0, "Areia", "Areia", tabelas.separadas(linhas))]
    return f


def test_furo_escolhido_no_bloco():
    """O bloco com o furo mais longe dá a mola do edifício que só tem esse furo; o vizinho segue o critério do edifício."""
    furos = tres()
    ed, projeto = edificio(furos)
    comandos_ = comandos.alterar(ed, ed.pavimentos[0].blocos[0].id, sondagem=furos[2].id)
    assert comandos_.alterados[0].depois.sondagem == furos[2].id
    ed.pavimentos[0].blocos[0].sondagem = furos[2].id
    assert kz(ed, projeto) == pytest.approx(kz(*edificio([furo("SP-03", 6.0, 12)])), rel=1e-12)
    assert "discretizada pela SP-03, a 6,0 m" in _avisos(portico.gerar(projeto, ed))[0]
    ed2, projeto2 = edificio(tres(), 2.0)
    antes = mbl._estacas(projeto2, ed2, ed2.pavimentos[0], ed2.pavimentos[0].blocos[1]).carga
    ed2.pavimentos[0].blocos[0].sondagem = ed2.pavimentos[0].sondagens[1].id
    assert mbl._estacas(projeto2, ed2, ed2.pavimentos[0], ed2.pavimentos[0].blocos[1]).carga == antes


@pytest.mark.parametrize("escolha, n", [("duas", 12.5), ("todas", (10 + 20 / 3 + 12 / 6) / 1.5), ("simples", 14.0), ("proxima", 10.0)])
def test_criterio_proprio_do_bloco(escolha, n):
    """Os pesos à mão da SE.3d, com o critério no bloco em vez de no edifício."""
    ed, projeto = edificio(tres())
    ed.pavimentos[0].blocos[0].sondagem = escolha
    fund = ed.pavimentos[0]
    assert mbl._estacas(projeto, ed, fund, fund.blocos[0]).fonte.lateral == pytest.approx(
        Fonte(perfis.do_edificio(edificio([furo("F", 1.0, n)])[0])[0], TIPO, 0.40, 1.5, 8.5).lateral)


@pytest.mark.parametrize("modelo", [mbl.SOLO, mbl.DISCRETIZADA])
def test_furo_apagado(modelo):
    """Sem o furo escolhido o bloco não passa para outro em silêncio: fica com a base dos critérios, com aviso, e a consistência avisa."""
    furos = tres()
    ed, projeto = edificio(furos)
    ed.pavimentos[0].blocos[0].sondagem = furos[1].id
    projeto.criterios[0].valor = float(modelo)
    assert not [p for p in validar(projeto) if p.caminho.endswith(".sondagem")]
    assert "SP-02" in _avisos(portico.gerar(projeto, ed))[0]
    ed.pavimentos[0].sondagens.remove(furos[1])
    [aviso] = _avisos(portico.gerar(projeto, ed))
    assert "base pelos critérios" in aviso and "sondagem escolhida não existe mais" in aviso
    [p] = [p for p in validar(projeto) if p.caminho.endswith("blocos[0].sondagem")]
    assert "escolha outra" in p.mensagem


def test_tubulao_e_base_com_o_furo_escolhido():
    ed, t, projeto = com_tubulao(furos=[furo("SP-01", 1.0, 20), furo("SP-02", 4.0, 45)])
    t.sondagem = ed.pavimentos[0].sondagens[1].id
    d = mtb.dados_do_tubulao(projeto, ed, ed.pavimentos[0], t)
    ed1, t1, projeto1 = com_tubulao(furos=[furo("SP-02", 4.0, 45)])
    d1 = mtb.dados_do_tubulao(projeto1, ed1, ed1.pavimentos[0], t1)
    assert d.sondagem == "SP-02" and (d.solo.kv, d.solo.tensao) == pytest.approx((d1.solo.kv, d1.solo.tensao))
    assert [n.kh for n in d.fuste.nos] == pytest.approx([n.kh for n in d1.fuste.nos])


def test_linha_do_crh():
    """Areia de N = 10 na linha «compacta» (N = 30, entre 500 em 20 e 800 em 40: 650 tf/m⁴): no nó a z m, k = 650·z·0,40·1 m, em tf/m."""
    [p] = perfis.do_edificio(edificio([com_linhas(furo("SP-01", 1.0, 10), horizontal="Areia compacta")])[0])
    f = Fonte(p, TIPO, 0.40, 1.5, 8.5)
    assert f.coeficiente_horizontal(2.0, 3.0) == pytest.approx(650.0 * 3.0 * 9.80665)
    [q] = perfis.do_edificio(edificio([furo("SP-01", 1.0, 10)])[0])
    comum = Fonte(q, TIPO, 0.40, 1.5, 8.5)
    assert (f.lateral, f.resistencia) == (comum.lateral, comum.resistencia)              # a capacidade segue o NSPT
    assert f.recalques([0.0])[0][0] == comum.recalques([0.0])[0][0]


def test_linha_do_modulo():
    """N = 10 cai na faixa de 500 kgf/cm²; na linha «muito compacta», 900: o recalque no solo cai na razão 500/900."""
    [p] = perfis.do_edificio(edificio([com_linhas(furo("SP-01", 1.0, 10), modulo="Areia muito compacta")])[0])
    [q] = perfis.do_edificio(edificio([furo("SP-01", 1.0, 10)])[0])
    f, comum = (Fonte(x, TIPO, 0.40, 1.5, 8.5) for x in (p, q))
    assert f.subcamadas(10.0, 12.0)[:, 2] == pytest.approx([900.0 * KGF_CM2] * 2)
    assert f.recalques([2.0])[0][0] == pytest.approx(comum.recalques([2.0])[0][0] * 5.0 / 9.0, rel=1e-9)
    base = bases.Base("S", 0.0, 0.0, 0.0, 2.0, 2.0)
    assert bases.solo(base, [p]).meios[0].medio == pytest.approx(bases.solo(base, [q]).meios[0].medio * 5.0 / 9.0, rel=1e-9)


def test_linha_da_tensao_basica():
    """Base de 2 × 2 m em areia de N = 10: σ₀ = 2 kgf/cm² (fator 1 com B = 2 m); na linha «compacta», 4. A admissível, N/5, não muda."""
    base = bases.Base("S", 0.0, 0.0, 0.0, 2.0, 2.0)
    [p] = perfis.do_edificio(edificio([com_linhas(furo("SP-01", 1.0, 10), tensao="Areia compacta")])[0])
    [q] = perfis.do_edificio(edificio([furo("SP-01", 1.0, 10)])[0])
    a, b = bases.solo(base, [p]), bases.solo(base, [q])
    assert (a.kv, b.kv) == pytest.approx((kv_nspt.kv_tabela(4.0 * KGF_CM2), kv_nspt.kv_tabela(2.0 * KGF_CM2)))
    assert a.tensao == b.tensao
    [r] = perfis.do_edificio(edificio([com_linhas(furo("SP-01", 1.0, 10), tensao="Rocha sã")])[0])
    assert bases.solo(base, [r]).kv == pytest.approx(kv_nspt.kv_tabela(30.0 * KGF_CM2))


def test_linha_so_na_camada_dela():
    """Duas camadas: a linha da de cima não passa da divisa."""
    f = furo("SP-01", 1.0, 10)
    f.camadas = [CamadaSolo(0.0, 5.0, "", "Areia", {"estaca.horizontal": "Argila mole"}), CamadaSolo(5.0, 20.0, "", "Areia")]
    [p] = perfis.do_edificio(edificio([f])[0])
    fonte, par = Fonte(p, TIPO, 0.40, 1.5, 8.5), padrao.parametros(0.40)
    assert fonte.coeficiente_horizontal(2.0, 3.0) == pytest.approx(200.0 * 9.80665 * 3.0)     # 150 em N = 3 e 300 em 6: 200 em 4
    assert fonte.coeficiente_horizontal(5.0, 6.0) == pytest.approx(par.coeficiente_horizontal("Areia", 10, 6.0))


def test_linhas_dao_o_valor_da_faixa():
    """A linha de cada estado dá o mesmo que a tabela lida no NSPT, nas divisas da NBR 6484."""
    par = padrao.parametros(0.40)
    divisas = {"Areia": (("fofa", 4), ("pouco compacta", 8), ("medianamente compacta", 18), ("compacta", 40), ("muito compacta", 41)),
               "Argila": (("muito mole", 2), ("mole", 5), ("média", 10), ("rija", 19), ("dura", 20))}
    for solo, linhas in divisas.items():
        for estado, n in linhas:
            assert par.modulo_do_solo(*tabelas.ESTADOS[f"{solo} {estado}"]) == par.modulo_do_solo(solo, n)
    assert tabelas.valor(tabelas.TENSAO, "Areia compacta") == "4,0 kgf/cm²"


def test_hash_arquivo_e_validacao(tmp_path):
    """Quem não escolheu nada mantém o hash de antes da SE.7b; a escolha muda o hash, vai ao arquivo e volta."""
    ed, projeto = edificio(tres())
    texto = str(revisoes._sem_revisao(revisoes.conteudo(projeto, ed)))
    assert "'linhas':" not in texto and "'sondagem':" not in texto
    antes = revisoes.calcular_hash(projeto, ed)
    s = ed.pavimentos[0].sondagens[0]
    s.camadas[0].linhas = {"estaca.modulo": "Areia compacta"}
    com_linha = revisoes.calcular_hash(projeto, ed)
    ed.pavimentos[0].blocos[0].sondagem = s.id
    assert len({antes, com_linha, revisoes.calcular_hash(projeto, ed)}) == 3
    caminho = tmp_path / "p.estr"
    arquivo.salvar(projeto, caminho)
    volta = arquivo.abrir(caminho).edificios[0]
    assert volta.pavimentos[0].sondagens[0].camadas[0].linhas == {"estaca.modulo": "Areia compacta"}
    assert da_fundacao(volta, volta.pavimentos[0].blocos[0])[0].nome == "SP-01"
    s.camadas[0].linhas = {"estaca.modulo": "Areia azul"}
    assert any("linha da tabela" in p.mensagem for p in validar(projeto))
    assert math.isfinite(kz(ed, projeto))                              # a linha desconhecida não entra no cálculo
