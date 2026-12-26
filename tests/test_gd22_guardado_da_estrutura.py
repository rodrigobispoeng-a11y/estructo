"""GD.22 (22/12/2026): numa operação com `folha.memoria()`, os sólidos dos quantitativos e o texto da marca do modelo são
contados uma vez enquanto só entram desenhos, e de novo quando um elemento muda. Oráculo: as mesmas contas sem memória."""
from estructo.desenho import folha as fl
from estructo.desenho import planta_folha as plf
from estructo.desenho import quantitativos_planta as qp
from estructo.modelo import CortePlanta, Obra, Projeto, adicionar_edificio
from estructo.modelo import comandos as cm
from estructo.modelo import elementos as el
from tests.test_elementos_fisicos import _modelo


def _contas(projeto, ed):
    marca = plf.entrada_do_modelo(projeto, ed)
    return [repr(qp.quantitativos_do_pavimento(ed, p.id)) for p in ed.pavimentos], str(marca), dict(marca.por_pavimento)


def _sem_memoria(projeto, ed):
    guardado = fl._MEMO.estrutura
    fl._MEMO.estrutura = None
    try:
        return _contas(projeto, ed)
    finally:
        fl._MEMO.estrutura = guardado


def test_guarda_nos_desenhos_e_refaz_nos_elementos(monkeypatch):
    projeto = Projeto(obra=Obra("X", autores=["A"]))
    ed = adicionar_edificio(projeto, _modelo())
    pav = next(p for p in ed.pavimentos if p.vigas)
    recortes = []
    original = qp._recortar
    monkeypatch.setattr(qp, "_recortar", lambda *a: recortes.append(1) or original(*a))
    fora = _contas(projeto, ed)
    with fl.memoria():
        inicio = _contas(projeto, ed)
        assert inicio == fora
        recortes.clear()
        # um desenho na planta: a estrutura é a mesma, a marca não
        cm.aplicar(ed, cm.criar(ed, el.DesenhoPlanta("Texto", nome="T1", pontos=[(0.0, 0.0)], texto="A"), pav.id))
        com_texto = _contas(projeto, ed)
        assert recortes == []
        assert com_texto == _sem_memoria(projeto, ed)
        assert com_texto[0] == inicio[0] and com_texto[1] != inicio[1]
        # um elemento da estrutura: tudo refeito
        viga = pav.vigas[0]
        recortes.clear()
        cm.aplicar(ed, cm.alterar(ed, viga.id, h=viga.h + 0.10))
        com_viga = _contas(projeto, ed)
        assert len(recortes) == len(ed.pavimentos)      # GD.31: cada pavimento recorta só o dele, uma vez
        assert com_viga == _sem_memoria(projeto, ed)
        assert com_viga[0] != com_texto[0] and com_viga[1] != com_texto[1]
        # os cortes do edifício mudam sem comando (o «Gerar detalhamento» os põe e tira)
        ed.cortes = list(ed.cortes) + [CortePlanta(titulo="Z")]
        assert _contas(projeto, ed) == _sem_memoria(projeto, ed)
    recortes.clear()
    _contas(projeto, ed)
    assert len(recortes) == len(ed.pavimentos)          # fora da memória nada fica guardado
