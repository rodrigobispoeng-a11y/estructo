"""D.2K: dados de pilar e viga (MOD-02, MOD-10, MOD-11 de docs/interface/PEDIDOS-07-11-2026.md).

Sem cálculo: nasce/morre, seções por planta, escopo da alteração, validação, arquivo e painel."""
import pytest

from estructo.modelo import ERRO, Edificio, Obra, Pavimento, Projeto, adicionar_edificio, duplicar_edificio, validar
from estructo.modelo import arquivo_provisorio as arq
from estructo.modelo import elementos as el
from estructo.modelo import template_edificio as tpl


def _edificio() -> Edificio:
    return Edificio("Torre", "Residencial", pavimentos=[
        Pavimento("Fundação", -1.5, 1.5, "Fundação"), Pavimento("Térreo", 0.0, 3.0, "Térreo"),
        Pavimento("Tipo", 3.0, 2.88, "Tipo", repeticoes=8), Pavimento("Cobertura", 26.04, 3.0, "Cobertura")])


def _ids(e):
    return {p.nome: p.id for p in e.pavimentos}


def _pilar(e, nasce="Fundação", morre="Cobertura") -> el.Pilar:
    """D-590: o pilar nasce no nível de `nasce` e chega ao de `morre`; cada lance fica na planta a que chega."""
    ids = _ids(e)
    p = el.Pilar("P1", nasce_pavimento_id=ids[nasce], morre_pavimento_id=ids[morre])
    el.sincronizar_lances(e, p)
    return p


def _problemas(e, caminho):
    proj = Projeto(obra=Obra("Obra", autores=["A"]))
    adicionar_edificio(proj, e)
    return [p for p in validar(proj) if caminho in p.caminho and p.severidade == ERRO]


# --- nasce / morre e seções por planta ----------------------------------------------------------
def test_um_lance_por_planta_entre_nasce_e_morre():
    e = _edificio()
    p = _pilar(e)
    assert [lc.pavimento_id for lc in p.lances] == [_ids(e)[n] for n in ("Térreo", "Tipo", "Cobertura")]
    p.lances[1].b = 0.30                        # lance que chega ao tipo mais largo
    p.morre_pavimento_id = _ids(e)["Tipo"]      # passa a morrer no tipo
    el.sincronizar_lances(e, p)
    assert [lc.pavimento_id for lc in p.lances] == [_ids(e)["Térreo"], _ids(e)["Tipo"]]
    assert p.lances[1].b == 0.30                # quem fica mantém a seção
    p.morre_pavimento_id = _ids(e)["Cobertura"]
    el.sincronizar_lances(e, p)
    assert len(p.lances) == 3 and (p.lances[2].b, p.lances[2].h) == (0.30, 0.40)   # copia a de baixo


def test_escopo_todas_as_plantas_com_a_mesma_secao_ou_so_a_atual():
    e = _edificio()
    p = _pilar(e, morre="Tipo")                  # 2 plantas (térreo e tipo), todas 20×40
    p.lances[0].h = 0.60                         # lance que chega ao térreo diferente: 20×60
    alteradas = el.alterar_secao(p, _ids(e)["Tipo"], b=0.25, escopo="todas")
    assert alteradas == [_ids(e)["Tipo"]]                               # só as que eram 20×40
    assert [(lc.b, lc.h) for lc in p.lances] == [(0.20, 0.60), (0.25, 0.40)]
    el.alterar_secao(p, _ids(e)["Tipo"], h=0.50, escopo="atual")
    assert [(lc.b, lc.h) for lc in p.lances] == [(0.20, 0.60), (0.25, 0.50)]
    with pytest.raises(KeyError):
        el.alterar_secao(p, _ids(e)["Cobertura"], b=0.3)                # o pilar não chega lá
    with pytest.raises(ValueError):
        el.alterar_secao(p, _ids(e)["Tipo"], b=0.3, escopo="algumas")


# --- validação -----------------------------------------------------------------------------------
def test_validacao_do_pilar():
    e = _edificio()
    p = _pilar(e)
    e.pilares.append(p)
    assert _problemas(e, "pilares") == []
    p.morre_pavimento_id = _ids(e)["Fundação"]
    p.nasce_pavimento_id = _ids(e)["Tipo"]
    assert any("abaixo" in x.mensagem for x in _problemas(e, "pilares"))
    p.nasce_pavimento_id, p.morre_pavimento_id = _ids(e)["Fundação"], _ids(e)["Cobertura"]
    p.lances[0].b = 0.0
    p.vinculo = "Elástico contínuo"
    p.fck = 52.0                                  # perfil 2014: sem expressão entre C50 e C55 (D-03)
    e.norma = "NBR 6118:2014 (só validação)"
    p.flambagem_x = 0.0
    mensagens = " | ".join(x.mensagem for x in _problemas(e, "pilares"))
    for trecho in ("maiores que zero", "mola", "fck", "flambagem"):
        assert trecho in mensagens
    e.pilares.append(el.Pilar("P1"))              # nome repetido e sem nasce/morre
    mensagens = " | ".join(x.mensagem for x in _problemas(e, "pilares[1]"))
    assert "repetido" in mensagens and "nasce" in mensagens and "morre" in mensagens


def test_validacao_da_viga():
    e = _edificio()
    tipo = e.pavimentos[2]
    v = el.Viga("V1")
    tipo.vigas.append(v)
    assert _problemas(e, "vigas") == []
    v.mesa = "Fixa"
    v.divisor_torcao = -1.0
    v.h = 0
    mensagens = " | ".join(x.mensagem for x in _problemas(e, "vigas"))
    assert "mesa" in mensagens and "divisor" in mensagens and "largura e altura" in mensagens
    tipo.vigas.append(el.Viga("V1"))
    assert any("repetido" in x.mensagem for x in _problemas(e, "vigas[1]"))


# --- arquivo, duplicação e template -------------------------------------------------------------
def test_arquivo_guarda_pilares_e_vigas(tmp_path):
    proj = Projeto(obra=Obra("Obra", autores=["A"]))
    e = adicionar_edificio(proj, _edificio())
    p = _pilar(e)
    p.trabalho, p.cobrimento, p.fck = "Só tração (tirante)", 0.035, 40.0
    e.pilares.append(p)
    e.pavimentos[2].vigas.append(el.Viga("V7", mesa="Fixa", mesa_largura=0.8, transicao="Sempre"))
    lido = arq.abrir(arq.salvar(proj, tmp_path / "obra.estructo"))
    e2 = lido.edificios[0]
    assert e2.pilares == e.pilares and e2.pavimentos[2].vigas == e.pavimentos[2].vigas
    assert isinstance(e2.pilares[0].lances[0], el.LancePilar)


def test_duplicar_edificio_religa_as_plantas_do_pilar():
    proj = Projeto(obra=Obra("Obra", autores=["A"]))
    e = adicionar_edificio(proj, _edificio())
    e.pilares.append(_pilar(e))
    e.pavimentos[2].vigas.append(el.Viga("V1"))
    copia = duplicar_edificio(proj, e, "Torre B")
    ids_copia = {p.id for p in copia.pavimentos}
    pc = copia.pilares[0]
    assert pc.id != e.pilares[0].id and copia.pavimentos[2].vigas[0].id != e.pavimentos[2].vigas[0].id
    assert {pc.nasce_pavimento_id, pc.morre_pavimento_id, *(lc.pavimento_id for lc in pc.lances)} <= ids_copia
    assert el.plantas_do_pilar(copia, pc) == copia.pavimentos[1:]


def test_template_nao_leva_elementos(tmp_path):
    e = _edificio()
    e.pilares.append(_pilar(e))
    e.pavimentos[2].vigas.append(el.Viga("V1"))
    t = tpl.ler(tpl.salvar(tpl.do_projeto(None, e), tmp_path / "t.estedf"))
    assert t.edificio.pilares == [] and all(p.vigas == [] for p in t.edificio.pavimentos)
    assert e.pilares and e.pavimentos[2].vigas          # o edifício original continua com eles


def test_deslocamento_do_titulo_invalido_no_pilar_e_na_laje():
    """PLA-37: o deslocamento do título vale para pilar e laje, com a mesma validação da viga."""
    from estructo.modelo.elementos import Laje, Pilar, problemas_do_titulo
    assert problemas_do_titulo(Pilar(deslocamento_titulo=(1.0, 2.0)), "p", "P1") == []
    assert problemas_do_titulo(Pilar(deslocamento_titulo=(float("nan"), 0.0)), "p", "P1")
    assert problemas_do_titulo(Laje(deslocamento_titulo=(1.0,)), "l", "L1")
