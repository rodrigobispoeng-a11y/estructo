"""BP.2d: o roteiro da conferência no Tekla, sem o Tekla: os sólidos contra a seção calculada à parte e a comparação que acusa a peça virada."""
from __future__ import annotations

import importlib.util
from pathlib import Path

import numpy as np
import pytest

from estructo.aco import biblioteca as bb
from estructo.aco import secoes as sc
from estructo.tekla.enviar import edificio_para_tekla
from estructo.tekla.receber import tekla_para_edificio
from estructo.tekla.simular import leitura


@pytest.fixture
def roteiro():
    spec = importlib.util.spec_from_file_location("tekla_perfis", Path(__file__).parents[1] / "tools" / "bench" / "tekla_perfis_do_escritorio.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    m.biblioteca()
    yield m
    bb.usar(bb.Biblioteca())


def _lido(m, e):
    """A leitura simulada, com o volume e o centro que as peças teriam."""
    lido = leitura(edificio_para_tekla(e))
    solidos = m.solidos(e)
    for p in lido["pecas"]:
        v, c, a, b = m.medidas(solidos[p["id"].split(":")[0]])
        p.update(volume=v, centro=c.tolist(), minimo=a.tolist(), maximo=b.tolist())
    return lido


def test_o_centro_da_viga_e_o_da_secao(roteiro):
    e = roteiro.edificio()
    solidos = roteiro.solidos(e)
    for v in e.pavimentos[1].vigas:
        s = sc.secao(v.perfil)
        volume, centro, baixo, alto = roteiro.medidas(solidos[v.id])
        assert volume == pytest.approx(s.area * 3.0 * 1e9, rel=0.01)
        assert centro[2] - baixo[2] == pytest.approx(1000 * s.yg, abs=0.6) and alto[2] - baixo[2] == pytest.approx(1000 * s.h, abs=0.1)


def test_vao_todas_as_pecas_e_a_virada_aparece(roteiro):
    e = roteiro.edificio()
    lido = _lido(roteiro, e)
    linhas = roteiro.comparar(e, lido)
    assert len(linhas) == 18 and all(x.startswith("igual") for x in linhas)
    p = next(p for p in lido["pecas"] if p["id"].startswith("PERF-V2"))
    p["centro"][2] = p["minimo"][2] + p["maximo"][2] - p["centro"][2]                      # de mesas trocadas: a caixa e o volume não mudam
    assert [x for x in roteiro.comparar(e, lido) if x.startswith("DIFERENTE")] == [x for x in roteiro.comparar(e, lido) if "PERF-V2" in x] != []


def test_nc_so_no_modelo_vazio_feito_para_isso(roteiro, monkeypatch):
    monkeypatch.setattr("sys.argv", ["x", "--nc", "pasta"])
    monkeypatch.setattr(roteiro.ponte, "gravar", lambda _d: pytest.fail("gravou no modelo errado"))
    for modelo, pecas in (("EST-TEKLA-01", []), ("TESTE", []), ("EST-TEKLA-NC", [{"id": "", "guid": "g"}])):
        monkeypatch.setattr(roteiro.ponte, "ler", lambda m=modelo, q=pecas: {"tekla": {"modelo": m}, "pecas": q})
        with pytest.raises(SystemExit, match="EST-TEKLA-NC, vazio"):
            roteiro.main()


def test_nc_aceita_o_nome_com_a_extensao(roteiro, monkeypatch):
    """O Tekla 2025 devolve «EST-TEKLA-01.db1» (lido no notebook em 26/12/2026)."""
    monkeypatch.setattr("sys.argv", ["x", "--nc", "pasta"])
    monkeypatch.setattr(roteiro.ponte, "ler", lambda: {"tekla": {"modelo": "EST-TEKLA-NC.db1"}, "pecas": []})
    monkeypatch.setattr(roteiro.ponte, "catalogo", lambda: {})                                  # passou da trava
    monkeypatch.setattr(roteiro, "edificio_para_tekla", lambda *_a: (_ for _ in ()).throw(InterruptedError))
    monkeypatch.setattr(roteiro.ponte, "gravar", lambda _d: {"apagadas": 0})
    with pytest.raises(InterruptedError):
        roteiro.main()


def test_nc_das_tres_vigas_e_a_comparacao(roteiro):
    """Oráculo: as medidas dadas aos perfis. A peça do Tekla com uma mesa mais curta tem de aparecer."""
    from dataclasses import replace

    from estructo.aco import cnc_dstv as nc
    vigas = roteiro.so_as_vigas(roteiro.edificio()).pavimentos[1].vigas
    pecas = [roteiro.nc_do_estructo(v.perfil) for v in vigas]
    assert [(p.codigo, p.comprimento) for p in pecas] == [("T", 3000.0), ("SO", 3000.0), ("L", 3000.0)]
    larguras = {c.face: max(q.y for q in c.pontos) - min(q.y for q in c.pontos) for c in pecas[1].contornos}
    assert larguras == pytest.approx({"v": 400, "o": 250, "u": 150}, abs=0.1)
    for p in pecas:
        volta = nc.ler(nc.escrever(p))
        assert roteiro.comparar_nc(p, volta) == []
        c = volta.contornos[0]
        volta.contornos[0] = replace(c, pontos=tuple(replace(q, x=min(q.x, 2990.0)) for q in c.pontos))
        assert [x[:6] for x in roteiro.comparar_nc(p, volta)] == [f"face {c.face}"]


def test_nc_do_t_com_furos_diz_a_face_de_cada_um(roteiro):
    """BP.2h. Oráculo: o furo da alma a 500 mm da ponta e a 60 mm do fundo; o da mesa a 1000 mm e a 30 mm da borda. No Tekla, os mesmos dois cilindros."""
    from dataclasses import replace

    from estructo.aco import cnc_dstv as nc
    e = roteiro.so_as_vigas(roteiro.edificio(), 1)
    [viga] = e.pavimentos[1].vigas
    [alma, mesa] = [f for f in roteiro.nc_do_estructo(viga.perfil, roteiro.FUROS_DO_T).furos if f.d == 22.0]
    achados = {f.face: (f.x, f.y) for f in (alma, mesa)}
    assert achados["v"] == pytest.approx((500, 60)) and achados["o"][0] == pytest.approx(1000) and min(achados["o"][1], 150 - achados["o"][1]) == pytest.approx(30)
    envio = edificio_para_tekla(e)
    roteiro.furar(envio)
    [peca] = [p for p in envio["pecas"] if p["id"].startswith("PERF-V1")]
    a, b = peca["cortes"]
    x, y, z = peca["inicio"][0], peca["inicio"][1], peca["inicio"][2] - 100                    # o fundo da viga
    assert a["perfil"] == b["perfil"] == "D22"
    assert (a["inicio"][0], a["inicio"][2]) == pytest.approx((x + 500, z + 60)) and a["inicio"][1] < y - 4 and a["fim"][1] > y + 4
    assert b["inicio"][0] == pytest.approx(x + 1000) and abs(b["inicio"][1] - y) == pytest.approx(45) and b["inicio"][2] < z + 190 and b["fim"][2] > z + 200
    meu = roteiro.nc_do_estructo(viga.perfil, roteiro.FUROS_DO_T)
    volta = nc.ler(nc.escrever(meu))
    assert roteiro.comparar_nc(meu, volta) == []
    volta.furos = [replace(f, face="o") for f in volta.furos]
    assert [x[:5] for x in roteiro.comparar_nc(meu, volta)] == ["furos"]


def test_so_leva_o_que_e_dele(roteiro):
    assert all(p["id"].startswith(roteiro.MEU) for p in edificio_para_tekla(roteiro.edificio())["pecas"])
    assert np.unique([p["perfil"] for p in edificio_para_tekla(roteiro.edificio())["pecas"]]).size == 3


def test_perfis_na_volta(roteiro):
    e = roteiro.edificio()
    volta, _avisos = tekla_para_edificio({**leitura(edificio_para_tekla(e)), "malhas": []})
    assert roteiro.perfis_de(volta) == roteiro.perfis_de(e) and sum(roteiro.perfis_de(e).values()) == 18


def test_viga_em_cantoneira_vai_pela_linha_do_meio(roteiro):
    """Medido no Tekla 2025 em 26/12/2026: na cantoneira o Y da peça corre na largura, e o lançamento pela linha de cima a desloca meia aba para o
    lado e meia para cima. As outras seções seguem pela linha de cima."""
    vigas = {p["id"].split(":")[0]: p for p in edificio_para_tekla(roteiro.edificio())["pecas"] if p["classe"] == "Viga" and p["tipo"] == "Viga"}
    assert (vigas["PERF-V1"]["meia_altura"], vigas["PERF-V2"]["meia_altura"]) == (100.0, 200.0)
    assert not vigas["PERF-V3"].get("meia_altura") and vigas["PERF-V3"]["inicio"][2] == pytest.approx(4000.0 - 75.0)
