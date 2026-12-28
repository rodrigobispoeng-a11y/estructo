"""PRE.23n (26/12/2026, D-4109): a laje alveolar e a π lançadas sem capa. Oráculos: contas à mão nas docstrings."""
import pytest

from estructo.aplicacoes import detalhar
from estructo.cargas import somatorios as sm
from estructo.geometria import solidos as so
from estructo.lajes import paineis_alveolares as lpa
from estructo.lajes import paineis_pi as lpi
from estructo.modelo import alveolares as al
from estructo.modelo import arquivo as arm
from estructo.modelo import comandos as cm
from estructo.modelo import validar
from estructo.modelo.elementos import CargaAplicada
from estructo.planta import dimensao_da_laje
from estructo.vigas import processamento as vp
from tests import test_laje_alveolar_pre8 as pre8
from tests import test_laje_pi_edificio_pre23 as pre23
from tests.test_tabela_alveolar_pre8b import tabela


def _alveolar(capa=0.0, t=None):
    projeto, e, pav = pre8.edificio_com_laje()
    pav.lajes[0].cargas = [CargaAplicada("Permanente", 1.0), CargaAplicada("Variável", 3.0)]
    cm.Historico(projeto).executar(al.distribuir_nas_lajes(e, [pav.lajes[0].id], pre8.secao(), capa, criterios=pre8.FIXA, tabela=t))
    return projeto, e, pav


def _pi(capa=0.0):
    projeto, e, pav = pre23.edificio()
    cm.Historico(projeto).executar(al.distribuir_nas_lajes(e, [pav.lajes[0].id], pre23.secao(), capa, 90.0))
    return projeto, e, pav


def _da_capa(projeto):
    return [p for p in validar(projeto) if p.severidade == "erro" and ("capa" in p.mensagem or "espessura" in p.mensagem)]


def test_lancar_sem_capa_e_voltar_a_capa():
    """Painel de 20 cm: laje de 20 sem capa e de 25 com 5. Entre 0 e 3 cm o comando recusa."""
    projeto, e, pav = _alveolar()
    laje = pav.lajes[0]
    assert (laje.espessura, laje.nervura.capa, dimensao_da_laje(laje)) == (0.20, 0.0, "h=20") and _da_capa(projeto) == []
    h = cm.Historico(projeto)
    h.executar(al.alterar(e, laje.id, capa=0.05))
    laje = pav.lajes[0]
    assert laje.espessura == pytest.approx(0.25) and dimensao_da_laje(laje) == "h=20+5"
    h.executar(al.alterar(e, laje.id, capa=0.0))
    assert pav.lajes[0].espessura == pytest.approx(0.20)
    for fina in (0.02, -0.05):
        with pytest.raises(cm.ComandoRecusado, match="sem capa, use zero"):
            al.alterar(e, pav.lajes[0].id, capa=fina)


def test_so_a_laje_de_paineis_dispensa_a_capa():
    from estructo.modelo.elementos import problemas_da_nervura
    _p, _e, pav = _alveolar()
    laje = pav.lajes[0]
    laje.tipo = "Treliçada"
    assert any("a capa deve ter espessura" in p.mensagem for p in problemas_da_nervura(laje, "x", "L1"))


@pytest.mark.parametrize("montar", [_alveolar, _pi])
def test_a_laje_e_so_o_painel(montar):
    """No 3D, nenhuma capa: o painel acaba no nível do piso. A carga dela na grelha cai do peso da capa: 25 · 0,05 = 1,25 kN/m² na área entre as faces das vigas."""
    projeto, e, pav = montar()
    solidos = so.solidos_da_laje_na_vista(e, pav.lajes[0], pav.id)
    assert solidos and not [s for s in solidos if s.tipo == "Laje"] and max(s.z1 for s in solidos) == pytest.approx(4.0)

    def pp(dados):
        projeto, e, pav = dados
        return sum(p.total for p in sm.somar(projeto, e, pav.id).parcelas if p.caso == "PP" and p.elemento_id == pav.lajes[0].id)
    livre = 6.70 * 4.70 - 2 * 0.05 ** 2 if montar is _alveolar else 9.60 * 7.60
    assert pp(montar(0.05)) - pp((projeto, e, pav)) == pytest.approx(1.25 * livre, rel=2e-3)


@pytest.mark.parametrize("montar, area, inercia", [
    (_alveolar, None, None),
    (_pi, 2.5 * 0.05 + 2 * 0.15 * 0.55, 0.0)])
def test_grelha_com_a_secao_do_painel(montar, area, inercia):
    """A barra da grelha tem a área do painel só, sem capa: na π de 2,50 m, 2,5 · 0,05 + 2 · 0,15 · 0,55 = 0,29 m². Sem a grelha, os pilares ficavam sem a
    carga da laje."""
    projeto, e, pav = montar()
    s = vp.resolver_grelha(projeto, e, pav.id).snapshot
    barras = [b for b in s.barras if b.tipo == "grelha_laje"]
    secoes = {x.id: x for x in s.secoes}
    maior = max((secoes[b.secao_id] for b in barras), key=lambda x: x.area)
    area = pre8.area_da_secao_na_mao() if area is None else area
    assert maior.area == pytest.approx(area, rel=1e-3) and maior.iy == pytest.approx(al.propriedades(pav.lajes[0].nervura.painel)[2], rel=1e-3)


def test_tabela_do_fabricante_sem_capa():
    """Vão de 4,85 m, 1 + 3 = 4 kN/m²: a tabela sem capa vale como está; a de 5 cm não vale; a tabela sem capa serve à laje com capa, que entra na sobrecarga
    (25 · 0,05 = 1,25)."""
    sem = tabela(capa=0.0)
    projeto, e, pav = _alveolar(t=sem)
    v = lpa.verificar(e, pav.id, pav.lajes[0])
    assert not v.motivo and v.paineis[2].sobrecarga == pytest.approx(4.0)
    with pytest.raises(cm.ComandoRecusado, match="pede capa de 5 cm e a laje é sem capa"):
        _alveolar(t=tabela())
    _p, e, pav = _alveolar(0.05, sem)
    assert lpa.verificar(e, pav.id, pav.lajes[0]).paineis[2].sobrecarga == pytest.approx(5.25)


def test_arquivo_guarda_a_laje_sem_capa(tmp_path):
    projeto, _e, _pav = _pi()
    arm.salvar(projeto, tmp_path / "x.estructo")
    de_volta = arm.abrir(tmp_path / "x.estructo")
    laje = de_volta.edificios[0].pavimentos[1].lajes[0]
    assert laje.nervura.capa == 0.0 and laje.nervura.paineis and _da_capa(de_volta) == []


def _textos(doc):
    return " | ".join(o.anotacao.texto for o in doc.objetos if o.anotacao is not None and o.anotacao.texto)


def test_pranchas_nao_falam_da_capa():
    projeto, e, _pav = _pi()
    docs = {d.nome: d for d in detalhar.gerar(projeto, e, ("pecas",))[0]}
    peca = _textos(docs["LP2"])
    assert "Painel sem capa" in peca and "Capa de" not in peca and "Tela da capa" not in peca
    montagem = _textos(next(d for n, d in docs.items() if "Montagem" in n))
    assert "Laje sem capa: os conectores das mesas ligam os painéis" in montagem and "capa fresca" not in montagem and "antes da capa" not in montagem
    memoria = lpi.linhas_da_memoria(lpi.pecas(e)[0])
    assert "sem capa" in memoria[0] and "na capa" not in memoria[1]
    projeto, e, _pav = _alveolar()
    alveolar = _textos(next(d for d in detalhar.gerar(projeto, e, ("pecas",))[0] if d.nome == "LA2"))
    assert "Painel sem capa" in alveolar and "Capa de" not in alveolar


def test_janela_aceita_zero_e_recusa_capa_fina(qtbot):
    from estructo_ui.janelas import paineis_alveolares as jpa
    j = jpa.JanelaPaineis([pre8.secao()], capa=0.0)
    qtbot.addWidget(j)
    j.tabela.selectRow(0)
    assert j.escolha()[1] == 0.0 and "sem capa" in j.aviso.text()
    j._sair()
    assert j.result() == 1
    j = jpa.JanelaPaineis([pre8.secao()], capa=0.02)
    qtbot.addWidget(j)
    j.tabela.selectRow(0)
    j._sair()
    assert j.result() == 0 and "no mínimo 3 cm" in j.aviso.text()
