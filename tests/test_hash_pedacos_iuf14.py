"""IU.F14 (05/12/2026, desempenho): o texto canônico do snapshot (o hash) guarda o pedaço de cada tupla de elementos.
Otimização que não muda nenhum valor; oráculo: `_texto_canonico_original` (asdict + `_canonico`, a conta de antes do
PG.16), no próprio teste, para o snapshot e para cópias com `replace` (as mesmas tuplas, outros casos)."""
from dataclasses import replace


def _snap():
    from test_fatia_laje import caso                # planta com laje sobre vigas e pilares (fatia de lajes)
    from estructo.aplicacoes import pilares_do_modelo as pm
    proj, ed, _ter, _laje = caso(lx=3.0, ly=6.0, hv=0.50, h=0.10, carga=3.0)
    return pm.portico_resolvido(proj, ed)[0]


def test_pedacos_guardados_dao_o_mesmo_texto():
    from estructo.analitico import contrato as ct
    ct._PEDACOS.clear()
    s = _snap()
    assert ct.texto_canonico(s) == ct._texto_canonico_original(s)
    assert any(chave[0] == "barras" for chave in ct._PEDACOS)
    # outra cópia com as mesmas barras e menos casos: o pedaço das barras vem guardado, o dos casos é refeito
    outro = replace(s, casos=s.casos[:1], cargas=tuple(c for c in s.cargas if c.caso == s.casos[0].id))
    assert ct.texto_canonico(outro) == ct._texto_canonico_original(outro)
    assert ct.com_hash(outro).hash != ct.com_hash(s).hash
    assert ct.texto_canonico(s) == ct._texto_canonico_original(s)


def test_tupla_nova_com_o_mesmo_id_nao_usa_o_pedaco_velho():
    from estructo.analitico import contrato as ct
    ct._PEDACOS.clear()
    s = _snap()
    ct.texto_canonico(s)
    # o pedaço guardado só vale para a MESMA tupla (`is`): uma tupla igual mas outra não o usa por engano
    outra = replace(s, nos=tuple(replace(n, x=n.x + 1.0) for n in s.nos))
    assert ct.texto_canonico(outra) == ct._texto_canonico_original(outra)
    assert ct.texto_canonico(outra) != ct.texto_canonico(s)


def test_lista_no_lugar_da_tupla_nao_e_guardada():
    from estructo.analitico import contrato as ct
    ct._PEDACOS.clear()
    s = _snap()
    lista = replace(s, barras=list(s.barras))
    ct._PEDACOS.clear()
    assert ct.texto_canonico(lista) == ct._texto_canonico_original(lista)
    assert not any(chave[0] == "barras" for chave in ct._PEDACOS)


def test_casca_guardada_mesma_matriz():
    """A matriz local da casca guardada pelo conteúdo é a da conta direta (`_Local`), bit a bit; a chave cobre todos
    os campos da `Casca` (campo novo sem entrar na chave daria uma casca velha)."""
    import dataclasses

    import numpy as np

    from estructo.analitico.solver import casca as cs
    assert [f.name for f in dataclasses.fields(cs.Casca)] == ["nos", "e", "nu", "t", "pressao", "carga", "f_membrana",
                                                              "f_flexao", "kh", "kv", "f_torcao", "empenada", "drilling"]
    cs._MEMORIA_LOCAIS.clear()
    nos = [(0.0, 0.0, 0.0), (2.0, 0.1, 0.0), (2.2, 1.5, 0.0), (-0.1, 1.4, 0.0)]
    c = cs.Casca((0, 1, 2, 3), 2.5e7, 0.2, 0.12, pressao=(1.0, 2.0, 3.0, 4.0), carga=(0.0, 0.0, -3.0), kv=1e4)
    a = cs.local(c, nos)
    assert cs.local(c, nos) is a                                  # a segunda vez vem guardada
    direto = cs._Local(c, nos)
    for nome in ("k", "f", "t", "kci", "kii_inv", "r", "xy"):
        assert np.array_equal(getattr(a, nome), getattr(direto, nome))
    assert cs.local(dataclasses.replace(c, t=0.15), nos) is not a  # outro dado, outra conta
    assert cs.local(dataclasses.replace(c, empenada=True), nos) is not a
    assert cs.local(dataclasses.replace(c, drilling=1.0), nos) is not a
    assert cs.local(dataclasses.replace(c, f_torcao=0.01), nos) is not a
    assert cs.local(c, [nos[0], nos[1], (2.2, 1.6, 0.0), nos[3]]) is not a
