"""D-2599 (VI.11b2c9): a comparação com um TQS que não calculou o hiperestático das RPUs roda sem ele.

O FOR<nnnn>M.GRE sintético tem a forma do V22/V26: com o hiperestático há um «CASO» com o bloco «ENGAST»; sem ele, só os
casos de carga («FORCAS»/«CARREG»)."""
from types import SimpleNamespace

import pytest

from estructo.tqs.importar_rpus import criterios_sem_hiperestatico, hiperestatico_na_grelha

SEM = "CASO               2               .0000\n    2   Peso Próprio\nFORCAS             7\n"
COM = SEM + "CASO               5               .0000\n    1   Hiperestático de protensão\nENGAST             1\n"


def _obra(tmp_path, grelhas: dict[str, str | None], com_rpu=("Tipo", "Cobertura")):
    plantas = []
    for nome, texto in grelhas.items():
        pasta = tmp_path / nome
        pasta.mkdir()
        if texto is not None:
            (pasta / "FOR0003M.GRE").write_bytes(texto.encode("cp850"))
        plantas.append(SimpleNamespace(nome=nome, ldf=pasta / f"{nome}.LDF"))
    pavs = [SimpleNamespace(nome=n, rpus=[object()] if n in com_rpu else []) for n in grelhas]
    return SimpleNamespace(plantas=plantas), SimpleNamespace(id="E", pavimentos=pavs)


def test_o_caso_do_hiperestatico_na_grelha(tmp_path):
    _obra(tmp_path, {"sem": SEM, "com": COM, "vazia": None})
    assert hiperestatico_na_grelha(tmp_path / "sem") is False
    assert hiperestatico_na_grelha(tmp_path / "com") is True
    assert hiperestatico_na_grelha(tmp_path / "vazia") is None


@pytest.mark.parametrize("grelhas, desliga", [
    ({"Térreo": SEM, "Tipo": SEM, "Cobertura": SEM}, True),
    ({"Térreo": SEM, "Tipo": SEM, "Cobertura": COM}, False),        # uma planta com o caso: o TQS calculou
    ({"Térreo": SEM, "Tipo": SEM, "Cobertura": None}, False),       # grelha que falta: não se sabe
    ({"Térreo": SEM}, False),                                       # obra sem RPU
])
def test_desliga_so_quando_o_tqs_nao_calculou_em_nenhuma_planta(tmp_path, grelhas, desliga):
    from estructo.lajes import hiperestatico as hp
    ed, edificio = _obra(tmp_path, grelhas)
    criterios = criterios_sem_hiperestatico(ed, edificio)
    assert bool(criterios) == desliga
    if desliga:
        projeto = SimpleNamespace(criterios=criterios)
        edificio.norma = "NBR 6118:2023"
        assert not hp.no_portico(projeto, edificio)
        assert not hp.na_grelha(projeto, edificio, SimpleNamespace(id="P"))


@pytest.mark.parametrize("texto, avisa", [(SEM, True), (COM, False)])
def test_a_importacao_avisa_e_nao_mexe_no_calculo(tmp_path, monkeypatch, texto, avisa):
    from estructo.tqs import importar_rpus as ir
    (tmp_path / "RPU-0003.DAT").write_bytes(b"RPU")         # o vazio é planta sem RPU (D-2970)
    (tmp_path / "FOR0003M.GRE").write_bytes(texto.encode("cp850"))
    rpu, reg = SimpleNamespace(), SimpleNamespace(numero=1)
    monkeypatch.setattr(ir, "ler_pavimento", lambda *_a: (SimpleNamespace(rpus=[reg]), [reg]))
    monkeypatch.setattr(ir, "rpu_do_tqs", lambda *_a: rpu)
    monkeypatch.setattr(ir, "altura_da_rpu", lambda *_a: None)
    monkeypatch.setattr(ir, "rtes_do_tqs", lambda *_a: ([], []))
    pav = SimpleNamespace(id="p", nome="Tipo", rpus=[], rtes=[])
    avisos = ir.importar_rpus(SimpleNamespace(pavimentos=[pav]), {"p": tmp_path})
    assert any("D-2599" in a for a in avisos) == avisa
    assert pav.rpus == [rpu]


def test_criterio_da_linha_de_comando_no_tipo_dele():
    from tools.validar_obra import criterio_tipado
    assert criterio_tipado("lajes_prot_hiperestatico_portico", 0.0) == "Não"
    assert criterio_tipado("lajes_prot_hiperestatico_portico", 1.0) == "Sim"
    assert criterio_tipado("vigas_mesa_extremo_pelo_momento", 0.0) is False
    with pytest.raises(SystemExit):
        criterio_tipado("p_delta_aplicar", 1.0)
