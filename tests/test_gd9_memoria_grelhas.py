"""GD.9 (14/12/2026): as grelhas do último global guardadas em disco, fora do projeto, para o «Gerar detalhamento» do
projeto aberto de novo. Oráculos: a grelha guardada volta igual (mesmo snapshot e mesmos resultados); o modelo mudado
(outra assinatura, D-16) não acha as grelhas para os textos, mas a etapa Protensão acha as do último global, como na
sessão; memória desligada não guarda nem acha nada."""
from __future__ import annotations

import pytest

from estructo.analitico import memoria_grelhas as mg


@pytest.fixture
def modelo(tmp_path, monkeypatch):
    monkeypatch.setenv("ESTRUCTO_MEMORIA_LANCES", str(tmp_path / "memoria-lances"))
    from tools.exemplo_3d import projeto_exemplo
    from estructo import processamento as prc
    from estructo.vigas import processamento as vp
    projeto = projeto_exemplo()
    e = projeto.edificios[0]
    pav = next(p for p in e.pavimentos if p.lajes)
    grelhas = {pav.id: vp.resolver_grelha(projeto, e, pav.id)}
    # as assinaturas que o fim do global entrega (`principal.processamento`: as da análise, RR.12 e FA.3); o exemplo
    # tem furo em viga, que fica fora delas
    return projeto, e, pav, grelhas, prc.assinaturas_da_analise(e, projeto.criterios)


def test_guarda_e_devolve_as_grelhas_do_modelo_igual(modelo):
    projeto, e, pav, grelhas, assin = modelo
    assert mg.guardar(e, assin, grelhas) == 1
    volta = mg.do_modelo(e, projeto.criterios)
    assert set(volta) == {pav.id}
    g, g0 = volta[pav.id], grelhas[pav.id]
    assert g.snapshot.hash == g0.snapshot.hash and g.resultados.keys() == g0.resultados.keys()
    for caso, r in g0.resultados.items():
        assert g.resultados[caso].deslocamentos == r.deslocamentos
    ultimo, a = mg.do_ultimo_global(e)
    assert set(ultimo) == {pav.id} and a == assin


def test_modelo_mudado_nao_acha_para_os_textos_mas_acha_o_ultimo_global(modelo):
    projeto, e, pav, grelhas, assin = modelo
    mg.guardar(e, assin, grelhas)
    laje = pav.lajes[0]
    laje.espessura += 0.01
    assert mg.do_modelo(e, projeto.criterios) == {}
    ultimo, a = mg.do_ultimo_global(e)
    assert set(ultimo) == {pav.id} and a == assin


def test_memoria_desligada(modelo, monkeypatch):
    projeto, e, pav, grelhas, assin = modelo
    monkeypatch.setenv("ESTRUCTO_MEMORIA_LANCES", "")
    assert mg.guardar(e, assin, grelhas) == 0
    assert mg.do_modelo(e, projeto.criterios) == {} and mg.do_ultimo_global(e) == ({}, None)


def test_segundo_global_igual_nao_regrava_as_grelhas(modelo, monkeypatch):
    """RR.17: com a mesma chave (modelo, critérios e código iguais) a grelha já guardada não é serializada de novo;
    só a data do arquivo é renovada, e a leitura devolve a mesma grelha."""
    projeto, e, pav, grelhas, assin = modelo
    assert mg.guardar(e, assin, grelhas) == 1
    gravadas = []
    original = mg._gravar
    monkeypatch.setattr(mg, "_gravar", lambda k, v: gravadas.append(v) or original(k, v))
    assert mg.guardar(e, assin, grelhas) == 1
    assert all(not hasattr(v, "snapshot") for v in gravadas)        # só a lista de ids e o «último global»
    volta = mg.do_modelo(e, projeto.criterios)
    assert volta[pav.id].snapshot.hash == grelhas[pav.id].snapshot.hash
