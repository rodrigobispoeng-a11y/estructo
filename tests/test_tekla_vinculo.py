"""TK.2b: a peça é reconhecida pelo GUID do Tekla. Oráculo: o que foi feito à mão nas peças lidas (mover, apagar, copiar)."""
import copy

import pytest

from estructo.modelo import Obra, Projeto, adicionar_edificio, arquivo, comandos, duplicar_edificio
from estructo.tekla.atualizar import planejar
from estructo.tekla.casar import casar
from estructo.tekla.enviar import edificio_para_tekla
from estructo.tekla.receber import tekla_para_edificio
from estructo.tekla.vinculo import depois_do_envio, pecas_do_modelo
from tekla_de_mentira import edificio_metalico
from test_tekla_atualizar import _da, _exemplo, _ler, _mover, _trocar_perfil, exemplo  # noqa: F401


def _enviado(e, envio="e1", lido=None):
    """O edifício enviado ao Tekla de mentira: o modelo que fica lá; o registro vai para o edifício."""
    dados = {**edificio_para_tekla(e), "envio": envio}
    lido = lido or {"pecas": [], "malhas": []}
    novo = _ler(e)
    novo["malhas"][0]["envio"] = envio
    e.ponte_tekla = depois_do_envio(e.ponte_tekla, lido, dados, {"mapa": {p["id"]: p["guid"] for p in novo["pecas"]}}, envio)
    return novo


@pytest.fixture
def enviado():
    e = edificio_metalico()
    return e, _enviado(e)


@pytest.fixture
def importado():
    """Obra feita no Tekla: as peças não têm identificação."""
    lido = _ler(edificio_metalico(), False)
    return tekla_para_edificio(copy.deepcopy(lido))[0], lido


def _linhas(plano, rotulo):
    return [t for r, t in plano.linhas if r == rotulo]


def _aplicar(e, plano, apagar=()):
    comandos.aplicar(e, plano.com_apagados(apagar))
    e.ponte_tekla = plano.registro(apagar)


@pytest.mark.parametrize("de_onde", ("enviado", "importado"))
def test_apagado_no_tekla_e_oferecido(request, de_onde):
    e, lido = request.getfixturevalue(de_onde)
    viga = e.pavimentos[1].vigas[0]
    lido["pecas"] = [p for p in lido["pecas"] if p["nome"] != viga.nome]
    plano = planejar(e, lido)
    assert plano.diferenca.vazia and list(plano.apagados.values()) == [viga.id]
    assert _linhas(plano, "Apagado no Tekla") == ["viga V1 (Mezanino)"] and not _linhas(plano, "Não estão no Tekla")
    _aplicar(e, plano)                                              # sem marcar, fica, e é oferecido de novo
    assert viga in e.pavimentos[1].vigas and planejar(e, lido).apagados
    _aplicar(e, planejar(e, lido), [viga.id])
    assert [v.nome for v in e.pavimentos[1].vigas] == ["V2", "V3"]
    assert planejar(e, lido).linhas == [("Resultado", "nada mudou no Tekla")]


def test_elemento_novo_daqui_nao_e_apagado_no_tekla(enviado):
    e, lido = enviado
    nova = copy.deepcopy(e.barras_metalicas[0])
    nova.id, nova.nome, nova.inicio, nova.fim = "nova", "B9", (0.0, 9.0, 0.0), (3.0, 9.0, 0.0)
    e.barras_metalicas.append(nova)
    plano = planejar(e, lido)
    assert not plano.apagados and _linhas(plano, "Não estão no Tekla")[0].startswith("B9.")


@pytest.mark.parametrize("nome,tipo", (("V1", "Viga"), ("B3", "BarraMetalica"), ("P2", "Pilar")))
def test_feito_no_tekla_e_movido_longe_e_o_mesmo(importado, nome, tipo):
    e, lido = importado
    lista = {"Viga": e.pavimentos[1].vigas, "Pilar": e.pilares, "BarraMetalica": e.barras_metalicas}[tipo]
    x = next(q for q in lista if q.nome == nome)
    for p in lido["pecas"]:
        if p["nome"] == nome:
            _mover(p, 0.0, 1500.0, 0.0)
    plano = planejar(e, lido)
    assert not plano.diferenca.criados and [q.id for q in plano.diferenca.alterados] == [x.id] and not plano.apagados
    ponto = {"Viga": lambda: x.pontos[0], "Pilar": lambda: (x.x, x.y), "BarraMetalica": lambda: x.inicio}[tipo]
    y = ponto()[1]
    _aplicar(e, plano)
    x = comandos.localizar(e, x.id)[3]
    assert ponto()[1] == pytest.approx(y + 1.5)
    assert planejar(e, lido).diferenca.vazia


def test_mudanca_daqui_na_peca_feita_no_tekla_nao_e_desfeita(importado):
    e, lido = importado
    e.pavimentos[1].vigas[0].perfil = "W 410 × 38,8"
    assert planejar(e, lido).diferenca.vazia


def test_copia_feita_no_tekla_e_peca_nova(enviado):
    """O Tekla copia também as propriedades do usuário: a cópia chega com a identificação da original."""
    e, lido = enviado
    copia = copy.deepcopy(_da(lido, "V1", "Viga")[0])
    _mover(copia, 0.0, 2500.0, 0.0)
    copia["guid"] = "copia"
    lido["pecas"].insert(0, copia)                                  # antes da original
    plano = planejar(e, lido)
    assert len(plano.diferenca.criados) == 1 and not plano.diferenca.alterados and not plano.apagados
    _aplicar(e, plano)
    assert planejar(e, lido).diferenca.vazia
    envio = edificio_para_tekla(e)
    pronto = casar(envio, envio, lido, conhecidas=pecas_do_modelo(e.ponte_tekla, lido))
    guids = {d["id"]: d["guid"] for d in pronto["pecas"]}
    assert len(set(guids.values())) == len(guids) == len(envio["pecas"]) and "copia" in guids.values()


def test_apagado_aqui_e_que_continua_no_tekla_nao_volta(enviado, importado):
    for e, lido in (enviado, importado):
        viga = e.pavimentos[1].vigas[1]
        comandos.aplicar(e, comandos.apagar(e, [viga.id], propagar=True))
        plano = planejar(e, lido)
        assert plano.diferenca.vazia and "V2" in _linhas(plano, "Só no Tekla")[0]


def test_modelo_fechado_sem_salvar_nao_apaga_nada(enviado):
    """O segundo envio criou uma barra; o modelo foi fechado sem salvar e aberto como estava no primeiro."""
    e, salvo = enviado
    nova = copy.deepcopy(e.barras_metalicas[0])
    nova.id, nova.nome, nova.inicio, nova.fim = "nova", "B9", (0.0, 9.0, 0.0), (3.0, 9.0, 0.0)
    e.barras_metalicas.append(nova)
    aberto = _enviado(e, "e2", salvo)
    assert planejar(e, aberto).linhas == [("Resultado", "nada mudou no Tekla")]
    plano = planejar(e, salvo)
    assert not plano.apagados and _linhas(plano, "Não estão no Tekla")[0].startswith("B9.")
    outro = _ler(edificio_metalico())
    for p in outro["pecas"]:
        p["guid"] = "x" + p["guid"]
    assert not planejar(e, outro).apagados


def test_apagado_so_numa_repeticao(exemplo):  # noqa: F811
    e, _lido, _ = exemplo
    lido = _enviado(e)
    tipo = next(p for p in e.pavimentos if p.repeticoes > 1)
    laje = tipo.lajes[0]
    dela = [p for p in lido["pecas"] if p["id"].startswith(laje.id)]
    lido["pecas"].remove(dela[0])
    plano = planejar(e, lido)
    assert not plano.apagados and "se repete" in _linhas(plano, "Não veio")[0]
    lido["pecas"] = [p for p in lido["pecas"] if p not in dela]
    plano = planejar(e, lido)
    assert list(plano.apagados.values()) == [laje.id]
    _aplicar(e, plano, [laje.id])
    assert laje.id not in {x.id for x in tipo.lajes}


def test_viga_mudada_e_pilar_apagado_no_mesmo_passo(enviado):
    """A viga perde a referência do pilar apagado sem perder o perfil que veio do Tekla."""
    e, lido = enviado
    e.pavimentos[1].vigas[0].apoios = [e.pilares[0].id, e.pilares[1].id]
    pilar = e.pilares[1]
    lido["pecas"] = [p for p in lido["pecas"] if not p["id"].startswith(pilar.id)]
    _trocar_perfil(_da(lido, "V1", "Viga")[0], "HI349-5.8-8.5*127", 349.0, 127.0)
    plano = planejar(e, lido)
    _aplicar(e, plano, [pilar.id])
    v = e.pavimentos[1].vigas[0]
    assert v.perfil == "W 360 × 32,9" and v.apoios == [e.pilares[0].id] and len(e.pilares) == 3


def test_reenvio_nao_recria_o_apagado_no_tekla(enviado, importado):
    for e, lido in (enviado, importado):
        lido["pecas"] = [p for p in lido["pecas"] if p["nome"] != "V1"]
        envio, conhecidas = edificio_para_tekla(e), pecas_do_modelo(e.ponte_tekla, lido)
        pronto = casar(envio, envio, lido, conhecidas=conhecidas)
        assert pronto["apagadas_no_tekla"] == ["V1"] and not any(d["nome"] == "V1" for d in pronto["pecas"])
        refeito = casar(envio, envio, lido, substituir=True, conhecidas=conhecidas)
        assert not refeito["apagadas_no_tekla"] and any(d["nome"] == "V1" for d in refeito["pecas"])


def test_reenvio_respeita_a_peca_do_tekla_mudada_depois_da_importacao(importado):
    e, lido = importado
    p = next(q for q in lido["pecas"] if q["nome"] == "V1")
    _trocar_perfil(p, "HI349-5.8-8.5*127", 349.0, 127.0)
    longe = next(q for q in lido["pecas"] if q["nome"] == "B3")
    _mover(longe, 0.0, 1500.0, 0.0)
    envio = edificio_para_tekla(e)
    pronto = casar(envio, envio, lido, conhecidas=pecas_do_modelo(e.ponte_tekla, lido))
    assert pronto["mudadas_no_tekla"] == ["B3", "V1"] and not pronto["secoes"] and not pronto["pecas"]
    e.ponte_tekla = depois_do_envio(e.ponte_tekla, lido, pronto, {"mapa": {}}, "e1")
    lido["malhas"][0].update(id="Estructo", envio="e1")
    assert {x.id for x in planejar(e, lido).diferenca.alterados} == {e.pavimentos[1].vigas[0].id, e.barras_metalicas[2].id}


def test_registro_vai_no_arquivo_e_nao_na_copia(enviado, tmp_path):
    e, _lido = enviado
    projeto = Projeto(obra=Obra(nome="OBRA-1"))
    adicionar_edificio(projeto, e)
    arquivo.salvar(projeto, tmp_path / "a.estr")
    assert arquivo.abrir(tmp_path / "a.estr").edificios[0].ponte_tekla == e.ponte_tekla
    assert duplicar_edificio(projeto, e, "Cópia").ponte_tekla == {} and e.ponte_tekla["pecas"]
