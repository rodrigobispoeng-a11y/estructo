"""H.5: arquivo de projeto `.estr` (ADR-0004).

Oráculo: a ida e volta tem de devolver o mesmo projeto, comparado por igualdade com uma cópia
profunda tirada antes de salvar; a contagem de linhas gravadas numa alteração é feita à mão (uma
viga alterada pelo histórico = a linha da viga + a linha do projeto, cuja revisão sobe).
"""
import copy
import os
import sqlite3
import time

import pytest

from estructo.modelo import Obra, Projeto, adicionar_edificio
from estructo.modelo import arquivo as arq
from estructo.modelo import arquivo_provisorio as prov
from estructo.modelo import comandos as cmd
from estructo.modelo import elementos as el
from estructo.modelo.emissao import Folha, emitir
from tests.test_elementos_fisicos import _modelo, _pav


@pytest.fixture
def ctx():
    proj = Projeto(obra=Obra("Obra São João", autores=["A"]))
    e = adicionar_edificio(proj, _modelo())
    return proj, e, cmd.Historico(proj), _pav(e, "Tipo")


def test_ida_e_volta_preserva_ids_e_geometria(ctx, tmp_path):
    proj, e, h, tipo = ctx
    h.executar(cmd.alterar(e, tipo.vigas[0].id, h=0.55))
    antes = copy.deepcopy(proj)
    caminho = arq.salvar(proj, tmp_path / "pasta com acento ç" / ("obra" + arq.EXTENSAO))
    assert arq.e_sqlite(caminho)
    lido = arq.abrir(caminho)
    assert lido == antes
    assert [p.id for p in lido.edificios[0].pilares] == [p.id for p in e.pilares]


def test_objetos_um_por_linha_com_tipo_e_pavimento(ctx, tmp_path):
    proj, e, _, tipo = ctx
    caminho = arq.salvar(proj, tmp_path / "p.estr")
    con = sqlite3.connect(caminho)
    linhas = sorted(con.execute("SELECT tipo, pavimento_id FROM objetos"))
    con.close()
    # oráculo: P1 e P2 (sem pavimento), V1 e V2, L1 e A1 no Tipo
    assert linhas == sorted([("Pilar", None), ("Pilar", None), ("Viga", tipo.id), ("Viga", tipo.id),
                             ("Laje", tipo.id), ("Abertura", tipo.id)])


def test_importa_json_provisorio_mantendo_ids(ctx, tmp_path):
    proj, e, _, _ = ctx
    antigo = prov.salvar(proj, tmp_path / "antigo.estructo.json")
    aberto = arq.abrir_detalhado(antigo)
    assert aberto.origem == "json_provisorio" and aberto.projeto == proj
    novo = arq.salvar(aberto.projeto, tmp_path / "novo.estr")
    assert arq.abrir(novo).edificios[0].pilares[0].id == e.pilares[0].id


def test_gravacao_atomica_nao_corrompe_o_original(ctx, tmp_path, monkeypatch):
    proj, e, _, tipo = ctx
    caminho = arq.salvar(proj, tmp_path / "p.estr")
    original = caminho.read_bytes()
    tipo.vigas[0].h = 0.9

    def falha(*_):
        raise OSError("queda simulada")
    monkeypatch.setattr(os, "replace", falha)
    with pytest.raises(OSError):
        arq.salvar(proj, caminho)
    assert caminho.read_bytes() == original
    assert [p.name for p in tmp_path.iterdir()] == ["p.estr"]       # sem temporário esquecido
    monkeypatch.undo()
    assert _pav(arq.abrir(caminho).edificios[0], "Tipo").vigas[0].h == 0.4


def test_numero_invalido_falha_antes_de_tocar_o_disco(ctx, tmp_path):
    proj, _, _, tipo = ctx
    caminho = arq.salvar(proj, tmp_path / "p.estr")
    original = caminho.read_bytes()
    tipo.vigas[0].h = float("nan")
    with pytest.raises(ValueError):
        arq.salvar(proj, caminho)
    assert caminho.read_bytes() == original


def test_gravar_so_o_que_mudou_e_as_diferencas(ctx, tmp_path):
    proj, e, h, tipo = ctx
    trabalho = arq.ArquivoProjeto.criar(proj, tmp_path / "trab" / "t.estr", tmp_path / "p.estr")
    dif = h.executar(cmd.alterar(e, tipo.vigas[0].id, h=0.6))
    g = trabalho.gravar(proj, [dif])
    assert (g.inseridas, g.alteradas, g.apagadas) == (0, 2, 0)          # viga + projeto (revisão)
    dif2 = h.executar(cmd.apagar(e, [tipo.aberturas[0].id]))
    g2 = trabalho.gravar(proj, [dif2])
    assert (g2.inseridas, g2.alteradas, g2.apagadas) == (0, 1, 1)
    assert [d["descricao"] for d in trabalho.diferencas()] == [dif.descricao, dif2.descricao]
    assert trabalho.diferencas()[0]["dados"]["alterados"][0]["depois"]["h"] == 0.6
    trabalho.salvar()
    assert arq.abrir(tmp_path / "p.estr") == proj
    trabalho.fechar()
    assert not (tmp_path / "trab" / "t.estr").exists()


def test_recuperacao_depois_de_queda(ctx, tmp_path):
    proj, e, h, tipo = ctx
    destino = arq.salvar(proj, tmp_path / "p.estr")
    trabalho, _ = arq.ArquivoProjeto.de_arquivo(destino, tmp_path / "t.estr")
    h.executar(cmd.alterar(e, tipo.vigas[0].id, h=0.7))
    trabalho.gravar(proj)
    del trabalho                                    # queda: não salvou nem fechou
    assert _pav(arq.recuperar(tmp_path / "t.estr").edificios[0], "Tipo").vigas[0].h == 0.7
    assert _pav(arq.abrir(destino).edificios[0], "Tipo").vigas[0].h == 0.4   # o do usuário não mudou


def test_falha_no_meio_da_gravacao_nao_grava_nada(ctx, tmp_path):
    proj, e, _, tipo = ctx
    trabalho = arq.ArquivoProjeto.criar(proj, tmp_path / "t.estr")
    tipo.vigas[0].h = 0.8
    tipo.lajes[0].espessura = float("inf")
    with pytest.raises(ValueError):
        trabalho.gravar(proj)
    tipo.lajes[0].espessura = 0.12
    assert _pav(arq.recuperar(tmp_path / "t.estr").edificios[0], "Tipo").vigas[0].h == 0.4
    assert trabalho.gravar(proj).alteradas == 1                # a viga ainda é diferença


def test_esquema_mais_novo_e_lixo_sao_erro_explicito(ctx, tmp_path):
    proj, _, _, _ = ctx
    caminho = arq.salvar(proj, tmp_path / "p.estr")
    con = sqlite3.connect(caminho)
    with con:
        con.execute("UPDATE manifesto SET valor = '99' WHERE chave = 'versao_esquema'")
    con.close()
    with pytest.raises(arq.ArquivoInvalido, match="mais novo"):
        arq.abrir(caminho)
    lixo = tmp_path / "lixo.estr"
    lixo.write_bytes(arq.CABECALHO_SQLITE + b"\x00" * 200)
    with pytest.raises(arq.ArquivoInvalido):
        arq.abrir(lixo)


def test_campo_desconhecido_e_recusado(ctx, tmp_path):
    proj, e, _, _ = ctx
    caminho = arq.salvar(proj, tmp_path / "p.estr")
    con = sqlite3.connect(caminho)
    with con:
        con.execute("UPDATE objetos SET dados = json_set(dados, '$.inventado', 1) WHERE id = ?", (e.pilares[0].id,))
    con.close()
    with pytest.raises(arq.ArquivoInvalido, match="inventado"):
        arq.abrir(caminho)


def test_migracao_em_memoria_e_emissao_so_leitura(ctx, tmp_path, monkeypatch):
    proj, e, _, _ = ctx
    sem_emissao = arq.salvar(proj, tmp_path / "q.estr")
    f = Folha("Formas — Tipo")
    emitir(f, "09/11/2026")
    e.folhas.append(f)
    caminho = arq.salvar(proj, tmp_path / "p.estr")
    original = caminho.read_bytes()
    chamadas = []
    monkeypatch.setattr(arq, "VERSAO_ESQUEMA", 2)          # esquema 2 simulado, migração 1 → 2
    monkeypatch.setitem(arq.MIGRACOES, 1, lambda con: chamadas.append(1))
    aberto = arq.abrir_detalhado(caminho)
    assert (aberto.esquema_original, aberto.somente_leitura, chamadas) == (1, True, [1])
    assert arq.abrir_detalhado(caminho, confirmar_migracao=True).somente_leitura is False
    assert caminho.read_bytes() == original             # abrir não muda o arquivo
    assert arq.abrir_detalhado(sem_emissao).somente_leitura is False
    monkeypatch.delitem(arq.MIGRACOES, 1)
    with pytest.raises(arq.ArquivoInvalido, match="sem migração"):
        arq.abrir(sem_emissao)


def test_compactar_e_restaurar_resultados(ctx, tmp_path):
    proj, _, _, _ = ctx
    caminho = arq.salvar(proj, tmp_path / "p.estr")
    resultados = tmp_path / "resultados"
    resultados.mkdir()
    conteudo = {"deslocamentos.npy": b"\x93NUMPY fake 1", "caso1.npy": b"igual", "caso2.npy": b"igual"}
    for nome, dados in conteudo.items():
        (resultados / nome).write_bytes(dados)
    pacote = arq.compactar(caminho, resultados, tmp_path / "envio" / "p-compactado.estr")
    assert arq.abrir(pacote) == proj
    extraidos = arq.restaurar(pacote, tmp_path / "restaurado")
    # oráculo: os três voltam, inclusive os dois de conteúdo igual
    assert {p.name: p.read_bytes() for p in extraidos} == conteudo
    con = sqlite3.connect(pacote)
    with con:
        con.execute("UPDATE blobs SET dados = zeroblob(10)")
    con.close()
    with pytest.raises(arq.ArquivoInvalido, match="corrompido"):
        arq.restaurar(pacote, tmp_path / "outra")
    assert not (tmp_path / "outra").exists()                 # nada extraído pela metade


def test_compactar_conforme_o_conteudo_escolhido(ctx, tmp_path):
    """FER-02: backup só com o modelo; completo com os resultados do processamento; envio sem eles
    (listagens e desenhos ainda não existem). Arquivo de outro tipo na pasta nunca entra."""
    proj, _, _, _ = ctx
    caminho = arq.salvar(proj, tmp_path / "p.estr")
    resultados = tmp_path / "resultados"
    resultados.mkdir()
    (resultados / "caso1.npy").write_bytes(b"um")
    (resultados / "anotacao.txt").write_bytes(b"fora")
    (resultados / "MAIUSCULO.NPY").write_bytes(b"fora")      # o restaurar recusaria: não entra
    esperado = {"backup": [], "envio": [], "completo": ["caso1.npy"]}
    for conteudo, nomes in esperado.items():
        pacote = arq.compactar(caminho, resultados, tmp_path / f"{conteudo}.estr", conteudo)
        assert arq.abrir(pacote) == proj
        assert arq.conteudo_compactado(pacote) == conteudo
        assert [p.name for p in arq.restaurar(pacote, tmp_path / f"r-{conteudo}")] == nomes
    # recompactar um completo como backup tira os resultados que ele levava
    novo = arq.compactar(tmp_path / "completo.estr", None, tmp_path / "de-novo.estr", "backup")
    assert arq.restaurar(novo, tmp_path / "r-de-novo") == []
    assert arq.conteudo_compactado(caminho) == ""
    with pytest.raises(ValueError, match="desconhecido"):
        arq.compactar(caminho, resultados, tmp_path / "z.estr", "tudo")


@pytest.mark.parametrize("nome", ["../fora.npy", "a\\b.npy", "x.npy:fluxo", "..", "", "x.txt"])
def test_restaurar_recusa_nome_perigoso(ctx, tmp_path, nome):
    import hashlib
    proj, _, _, _ = ctx
    caminho = arq.salvar(proj, tmp_path / "p.estr")
    con = sqlite3.connect(caminho)
    with con:
        con.execute("INSERT INTO blobs (nome, hash, dados) VALUES (?, ?, ?)",
                    (nome, hashlib.sha256(b"x").hexdigest(), b"x"))
    con.close()
    with pytest.raises(arq.ArquivoInvalido, match="nome"):
        arq.restaurar(caminho, tmp_path / "r" / "s")
    assert not (tmp_path / "r").exists()


@pytest.mark.parametrize("pasta", ["Lote #3", "q=1&r=2", "100%20x"])   # "?" não é válido no Windows
def test_caminho_com_caracteres_de_uri(ctx, tmp_path, pasta):
    proj, _, _, _ = ctx
    caminho = arq.salvar(proj, tmp_path / pasta / "p.estr")
    assert arq.abrir(caminho) == proj
    assert sorted(p.name for p in tmp_path.iterdir()) == [pasta]   # nenhum arquivo criado fora do lugar


def test_id_repetido_recusa_salvar_sem_perder_dados(ctx, tmp_path):
    proj, e, _, tipo = ctx
    caminho = arq.salvar(proj, tmp_path / "p.estr")
    original = caminho.read_bytes()
    dup = copy.deepcopy(tipo.vigas[0])
    dup.nome = "V9"
    tipo.vigas.append(dup)                           # mesmo ID de V1
    with pytest.raises(arq.ArquivoInvalido, match="ID repetido"):
        arq.salvar(proj, caminho)
    tipo.vigas.pop()
    proj.edificios.append(copy.deepcopy(e))          # edifício com o mesmo ID
    with pytest.raises(arq.ArquivoInvalido, match="ID repetido"):
        arq.salvar(proj, caminho)
    assert caminho.read_bytes() == original


def test_recuperacao_com_transacao_interrompida(ctx, tmp_path):
    """Queda de verdade no meio da gravação: o processo morre com a transação aberta e deixa o journal."""
    import subprocess
    import sys
    proj, e, h, tipo = ctx
    trabalho = arq.ArquivoProjeto.criar(proj, tmp_path / "t.estr")
    trabalho.fechar(apagar_trabalho=False)
    script = (
        "import os, sqlite3, sys\n"
        "con = sqlite3.connect(sys.argv[1])\n"
        "con.execute('BEGIN')\n"
        "con.execute(\"UPDATE objetos SET dados = 'lixo'\")\n"
        "os._exit(0)\n")
    subprocess.run([sys.executable, "-c", script, str(tmp_path / "t.estr")], check=True)
    assert (tmp_path / "t.estr-journal").exists()
    assert arq.recuperar(tmp_path / "t.estr") == proj      # a transação incompleta é desfeita


def test_de_arquivo_preserva_diferencas_e_resultados(ctx, tmp_path):
    proj, e, h, tipo = ctx
    trabalho = arq.ArquivoProjeto.criar(proj, tmp_path / "t1.estr", tmp_path / "p.estr")
    trabalho.gravar(proj, [h.executar(cmd.alterar(e, tipo.vigas[0].id, h=0.6))])
    trabalho.salvar()
    trabalho.fechar()
    (tmp_path / "res").mkdir()
    (tmp_path / "res" / "r.npy").write_bytes(b"r")
    pacote = arq.compactar(tmp_path / "p.estr", tmp_path / "res", tmp_path / "c.estr")
    segundo, _ = arq.ArquivoProjeto.de_arquivo(pacote, tmp_path / "t2.estr")
    segundo.salvar(tmp_path / "copia.estr")
    assert len(segundo.diferencas()) == 1
    segundo.fechar()
    assert [p.name for p in arq.restaurar(tmp_path / "copia.estr", tmp_path / "volta")] == ["r.npy"]


def test_arquivo_que_nao_e_projeto(tmp_path):
    binario = tmp_path / "x.estr"
    binario.write_bytes(bytes(range(256)))
    with pytest.raises(arq.ArquivoInvalido):
        arq.abrir(binario)
    vazio_sqlite = tmp_path / "v.estr"
    con = sqlite3.connect(vazio_sqlite)
    with con:
        con.execute("CREATE TABLE manifesto (chave TEXT PRIMARY KEY, valor TEXT NOT NULL)")
        con.executemany("INSERT INTO manifesto VALUES (?, ?)", [("formato", arq.FORMATO), ("versao_esquema", "1")])
    con.close()
    with pytest.raises(arq.ArquivoInvalido, match="incompleto"):
        arq.abrir(vazio_sqlite)


def _sintetico():
    """10 pavimentos × 20 pilares × 30 vigas × 15 lajes (ADR-0004, medição do H.5)."""
    from estructo.modelo import Edificio, Pavimento
    e = Edificio(nome="Sintético")
    e.pavimentos = [Pavimento(f"P{k}", 3.0 * k, 3.0, "Tipo") for k in range(10)]
    for i in range(20):
        p = el.Pilar(f"P{i + 1}", x=float(i % 5) * 5, y=float(i // 5) * 5,
                     nasce_pavimento_id=e.pavimentos[0].id, morre_pavimento_id=e.pavimentos[-1].id)
        p.lances = [el.LancePilar(pv.id) for pv in e.pavimentos]
        e.pilares.append(p)
    for pv in e.pavimentos:
        pv.vigas = [el.Viga(f"V{j + 1}", pontos=[(0.0, float(j)), (20.0, float(j))]) for j in range(30)]
        pv.lajes = [el.Laje(f"L{j + 1}", contorno=[(j, 0.0), (j + 1.0, 0.0), (j + 1.0, 1.0), (j, 1.0)])
                    for j in range(15)]
    return e


def test_medicao_no_edificio_sintetico(tmp_path):
    proj = Projeto(obra=Obra("Sintética", autores=["A"]))
    e = adicionar_edificio(proj, _sintetico())
    h = cmd.Historico(proj)
    t0 = time.perf_counter()
    destino = arq.salvar(proj, tmp_path / "s.estr")
    t_salvar = time.perf_counter() - t0
    t0 = time.perf_counter()
    trabalho, aberto = arq.ArquivoProjeto.de_arquivo(destino, tmp_path / "t.estr")
    t_abrir = time.perf_counter() - t0
    proj, e = aberto.projeto, aberto.projeto.edificios[0]      # o programa edita o projeto aberto
    h = cmd.Historico(proj)
    viga = e.pavimentos[5].vigas[7]
    dif = h.executar(cmd.alterar(e, viga.id, h=0.65))
    t0 = time.perf_counter()
    g = trabalho.gravar(proj, [dif])
    t_gravar = time.perf_counter() - t0
    t0 = time.perf_counter()
    trabalho.salvar()
    t_copiar = time.perf_counter() - t0
    t0 = time.perf_counter()
    lido = arq.abrir(destino)
    t_reabrir = time.perf_counter() - t0
    trabalho.fechar()
    assert (g.alteradas, g.inseridas, g.apagadas) == (2, 0, 0)
    assert lido == proj
    print(f"\nH.5 medição: salvar {t_salvar*1e3:.0f} ms, abrir {t_abrir*1e3:.0f} ms, gravar alteração "
          f"{t_gravar*1e3:.0f} ms, salvar trabalho {t_copiar*1e3:.0f} ms, reabrir {t_reabrir*1e3:.0f} ms")
    assert t_gravar < 2.0              # limite folgado para a CI; o de 200 ms do ADR é no Predator
