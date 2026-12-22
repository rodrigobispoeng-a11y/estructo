"""VI.10b5 (achado C9 da validação por obras reais, 06/12/2026): o processamento não pode depender do PYTHONHASHSEED nem
dos UUIDs dos elementos.

Na 5ª e na 6ª rodada do VI.10, o mesmo código de análise deu resultados diferentes na mesma obra. Causa achada: cada
rodada importa a obra de novo e cada importação dá UUIDs novos; os desempates da montagem eram pela ordem dos IDs (quem
fica com o volume do cruzamento de vigas, que barra recebe a carga pontual que cai num nó, a planta do nó comum a duas
plantas na mesma cota), então o peso próprio de cada viga e as cargas transferidas mudavam de uma rodada para outra.

Oráculos (sem número de livro: a propriedade é a própria igualdade):
1. com os mesmos ids, o resultado do processamento global é o mesmo texto, bit a bit, com PYTHONHASHSEED 0 e 1 (dois
   processos);
2. o mesmo edifício com os ids em ordem inversa dá as mesmas cargas por barra (identificada pela geometria) na grelha e
   no pórtico e as mesmas reações, a menos do arredondamento da soma (a ordem de montagem do solver muda);
3. a importação do TQS com `semente_ids` dá os mesmos ids nas duas vezes;
4. a regra antiga «a viga de ID menor fica com o canto» (D-57/K.4b) continua valendo quando o ID é o nome (oráculo do
   `test_cargas_k4a`): o nome vem antes do ID.
"""
import math
import os
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

import pytest

from estructo.analitico import cargas as cg
from estructo.analitico import grelha, portico, transferencia
from estructo.analitico.solver import snapshot as ss
from estructo.modelo import Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el
from estructo.modelo.ids import ids_reproduziveis, novo_id

RAIZ = Path(__file__).resolve().parents[1]


def edificio(ids: str = "nomes"):
    """Duas lajes de 4 × 4 m lado a lado (8 × 4 m), vigas 20 × 50 nos eixos x = 0, 4, 8 e y = 0, 4 (as do meio se
    cruzam com as de borda na mesma faixa de cotas), pilares nos seis cruzamentos, 1,5 kN/m² nas lajes e uma carga
    pontual de 10 kN (permanente) exatamente no cruzamento V2 × VB (4; 0), nó comum a duas barras de viga. `ids`:
    «nomes» (ids na ordem dos nomes), «inversos» (na ordem contrária: o desempate pelo id escolheria o outro) ou
    «gerados» (os de `novo_id`)."""
    from test_grelha_pavimento import _pilar
    ed = Edificio("Determinismo", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                             Pavimento("Térreo", 3.0, 3.0, "Tipo")])
    proj = Projeto(edificios=[ed])
    fund, ter = ed.pavimentos
    for i, (x, y) in enumerate(((0, 0), (4, 0), (8, 0), (0, 4), (4, 4), (8, 4)), start=1):
        _pilar(ed, f"P{i}", float(x), float(y), fund, fund)
    eixos = {"V1": [(0.0, 0.0), (0.0, 4.0)], "V2": [(4.0, 0.0), (4.0, 4.0)], "V3": [(8.0, 0.0), (8.0, 4.0)],
             "VA": [(0.0, 4.0), (8.0, 4.0)], "VB": [(0.0, 0.0), (8.0, 0.0)]}
    for nome, pts in eixos.items():
        ter.vigas.append(el.Viga(nome, b=0.20, h=0.50, pontos=pts))
    for nome, x0 in (("L1", 0.0), ("L2", 4.0)):
        laje = el.Laje(nome, contorno=[(x0, 0.0), (x0 + 4.0, 0.0), (x0 + 4.0, 4.0), (x0, 4.0)], espessura=0.12)
        laje.cargas.append(el.CargaAplicada(valor=1.5, descricao="revestimento"))
        ter.lajes.append(laje)
    ter.cargas_pontuais.append(el.CargaPontual(pontos=[(4.0, 0.0)], permanente=[0.0, 0.0, 10.0, 0.0, 0.0],
                                               variavel=[0.0] * 5))
    if ids != "gerados":
        for tipo, lista in (("p", ed.pilares), ("v", ter.vigas), ("l", ter.lajes)):
            nomes = sorted(x.nome for x in lista)
            for x in lista:
                k = nomes.index(x.nome)
                x.id = f"{tipo}-{(len(nomes) - k) if ids == 'inversos' else k + 1:02d}"
    return proj, ed, ter


def _cargas_por_barra(snap) -> dict:
    """{(pontas da barra, caso): [ΣFz, ΣFz·posição, ΣMx, ΣMy, Σq·L]}: a carga de cada barra pela geometria, sem ids."""
    geo = {n.id: (round(n.x, 6), round(n.y, 6), round(n.z, 6)) for n in snap.nos}
    barra = {b.id: (tuple(sorted((geo[b.no_i], geo[b.no_j]))), b.tipo) for b in snap.barras}
    comp = {b.id: math.dist(geo[b.no_i], geo[b.no_j]) for b in snap.barras}
    saida = defaultdict(lambda: [0.0] * 5)
    for c in snap.cargas_concentradas:
        v = saida[(barra[c.barra_id], c.caso)]
        v[0] += c.forca[2]
        v[1] += c.forca[2] * c.posicao
        v[2] += c.momento[0]
        v[3] += c.momento[1]
    for c in snap.cargas:
        t = (c.trecho[1] - c.trecho[0]) if c.trecho else comp[c.barra_id]
        saida[(barra[c.barra_id], c.caso)][4] += c.q[2] * t
    return dict(saida)


def _reacoes(snap) -> dict:
    geo = {n.id: (round(n.x, 6), round(n.y, 6), round(n.z, 6)) for n in snap.nos}
    saida = defaultdict(lambda: [0.0] * 6)
    for caso in sorted(c.id for c in snap.casos):
        r = ss.resolver_snapshot(snap, caso)
        for no, v in r.reacoes.items():
            acc = saida[(caso, geo[no])]
            for i, x in enumerate(v):
                acc[i] += x
    return dict(saida)


def _iguais(a: dict, b: dict, tol: float) -> list:
    """Chaves com diferença acima de `tol` (absoluta, kN e kN·m)."""
    return [k for k in set(a) | set(b)
            if k not in a or k not in b or max(abs(x - y) for x, y in zip(a[k], b[k], strict=True)) > tol]


@pytest.mark.usefixtures("area_de_carga_nos_eixos")
def test_ids_invertidos_dao_as_mesmas_cargas_e_reacoes():
    """Oráculo 2: o mesmo edifício com os ids na ordem dos nomes e na ordem contrária; grelha carregada e pórtico
    transferido com as mesmas cargas em cada barra e as mesmas reações (tolerância 1e-8 kN, a soma em outra ordem)."""
    saidas = []
    for ids in ("nomes", "inversos"):
        proj, ed, ter = edificio(ids)
        g = cg.carregar_grelha(proj, ed, grelha.gerar(proj, ed, ter.id), ter.id)
        p = transferencia.transferir_edificio(proj, ed, cg.carregar_portico(proj, ed, portico.gerar(proj, ed))).portico
        saidas.append((_cargas_por_barra(g), _cargas_por_barra(p), _reacoes(g), _reacoes(p)))
    (ga, pa, rga, rpa), (gb, pb, rgb, rpb) = saidas
    assert ga and pa and rga and rpa
    # balanço da grelha, à mão: 1,5 kN/m² × 8 × 4 m (contorno nos eixos) + 10 kN da pontual = 58 kN para baixo
    assert sum(v[0] + v[4] for (_b, caso), v in ga.items() if caso == "Permanente") == pytest.approx(-58.0, abs=1e-6)
    assert _iguais(ga, gb, 1e-8) == []
    assert _iguais(pa, pb, 1e-8) == []
    assert _iguais(rga, rgb, 1e-8) == []
    assert _iguais(rpa, rpb, 1e-8) == []


def test_canto_continua_com_a_viga_de_id_menor_quando_o_id_e_o_nome():
    """Oráculo 4 (o do `test_cargas_k4a`, D-57/K.4b): com IDs iguais aos nomes, V1 e V2 ficam com os cantos. Com os
    nomes trocados e os IDs mantidos, quem fica com o canto acompanha o nome (V1 e V2), não o ID."""
    from estructo.cargas import somatorios as som

    from test_cargas_k4a import _caso
    proj, ed, tipo, _laje = _caso()
    vol = {p.nome: p.medida for p in som.somar(proj, ed, tipo.id).parcelas if p.caso == "PP"}
    assert vol == pytest.approx({"L1": 1.0488, "V1": 0.42, "V2": 0.42, "V3": 0.23, "V4": 0.23}, rel=1e-12)
    proj, ed, tipo, _laje = _caso()
    for v, novo in zip(tipo.vigas, ("Z4", "Z3", "Z2", "Z1"), strict=True):
        v.id = novo                                       # V1..V4 com IDs em ordem contrária à dos nomes
    vol = {p.nome: p.medida for p in som.somar(proj, ed, tipo.id).parcelas if p.caso == "PP"}
    assert vol == pytest.approx({"L1": 1.0488, "V1": 0.42, "V2": 0.42, "V3": 0.23, "V4": 0.23}, rel=1e-12)


def test_ids_reproduziveis():
    with ids_reproduziveis("obra A"):
        a = [novo_id() for _ in range(3)]
        laje = el.Laje("L1", contorno=[(0, 0), (1, 0), (1, 1)], espessura=0.1)
    with ids_reproduziveis("obra A"):
        b = [novo_id() for _ in range(3)]
        laje_b = el.Laje("L1", contorno=[(0, 0), (1, 0), (1, 1)], espessura=0.1)
    with ids_reproduziveis("obra B"):
        c = [novo_id() for _ in range(3)]
    assert a == b and laje.id == laje_b.id and len(set(a)) == 3
    assert not set(a) & set(c)
    fora = {novo_id() for _ in range(3)}                  # fora do bloco: aleatórios, como sempre
    assert len(fora) == 3 and not fora & set(a)


def test_importacao_com_semente_da_os_mesmos_ids(tmp_path):
    """Oráculo 3: a mesma pasta do TQS (inventada, a do `test_tqs_edificio_pasta`) importada duas vezes com a mesma
    semente dá o mesmo edifício, id por id; sem semente, ids diferentes."""
    from dataclasses import asdict

    from estructo.tqs.edificio_pasta import importar, ler_pasta

    from test_tqs_edificio_pasta import LDF_BASE, LDF_TOPO, _lst, _tabcar
    raiz = _pasta_tqs(tmp_path, LDF_BASE, LDF_TOPO, _lst, _tabcar)
    um, _ = importar(ler_pasta(raiz), 30.0, semente_ids="VI.10:EDIF-T")
    dois, _ = importar(ler_pasta(raiz), 30.0, semente_ids="VI.10:EDIF-T")
    assert asdict(um) == asdict(dois)
    tres, _ = importar(ler_pasta(raiz), 30.0)
    assert tres.id != um.id and {p.id for p in tres.pilares}.isdisjoint({p.id for p in um.pilares})


def _pasta_tqs(tmp_path, ldf_base, ldf_topo, lst, tabcar):
    raiz = tmp_path / "EDIF-T"
    for nome, ldf, linhas in (
            ("Fundacao", ldf_base, [" 0     Fundacao            .0          .0      1    NAS  TERREO\n"]),
            ("Cobertura", ldf_topo, [" 1     Cobertura          3.0         3.0      1    CON        \n"])):
        (raiz / nome).mkdir(parents=True)
        (raiz / nome / f"{nome}.LDF").write_bytes(ldf.encode("latin-1"))
        (raiz / nome / f"{nome}.LST").write_bytes(lst("EDIF-T", nome, nome, linhas).encode("latin-1"))
    (raiz / "TABCAR.DAT").write_bytes(tabcar())
    return raiz


# Oráculo 1: o processamento global em dois processos com PYTHONHASHSEED diferentes; o texto de saída tem de ser igual
_ROTEIRO = r"""
import hashlib, os, re, sys
sys.path[:0] = [{raiz!r}, {testes!r}]
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from estructo import criterios as cr
from estructo.analitico import contrato as ct
from estructo import execucao_global as eg
from estructo.aplicacoes import pilares_do_modelo as pm
from estructo.modelo.ids import ids_reproduziveis
from test_determinismo_vi10b5 import edificio
with ids_reproduziveis("VI.10b5"):
    proj, ed, ter = edificio("gerados")
r = eg.executar(proj, ed, ("portico", "vigas", "pilares"))
partes = [repr(sorted(r.erros.items())), repr(sorted(r.erros_vigas.items())), repr(r.avisos_portico)]
partes.append(ct.texto_canonico(pm.portico_resolvido(proj, ed)[0]))
for pid in sorted(r.vigas):
    for vid in sorted(r.vigas[pid].vigas):
        vp = r.vigas[pid].vigas[vid]
        partes += [repr(getattr(vp, c)) for c in ("esforco", "dimensionamento", "armacao", "flechas", "avisos", "erro")]
partes.append(repr(r.pilares))
# `marcas` das armações é um dicionário por id() do objeto (endereço de memória): fica fora, o resto é comparado
texto = re.sub(r"\b\d{{12,}}: ", "#: ", "\n".join(partes))
assert not re.search(r" at 0x[0-9a-f]+", texto), "endereço de memória no texto comparado"
print(hashlib.sha256(texto.encode()).hexdigest(), len(texto))
"""


@pytest.mark.usefixtures("area_de_carga_nos_eixos")
def test_processamento_global_igual_bit_a_bit_com_hashseed_diferente():
    roteiro = _ROTEIRO.format(raiz=str(RAIZ), testes=str(RAIZ / "tests"))
    saidas = []
    for semente in ("0", "1"):
        env = {**os.environ, "PYTHONHASHSEED": semente, "QT_QPA_PLATFORM": "offscreen"}
        p = subprocess.run([sys.executable, "-c", roteiro], capture_output=True, text=True, env=env, cwd=RAIZ,
                           timeout=900)
        assert p.returncode == 0, p.stderr[-3000:]
        saidas.append(p.stdout.split())
    assert saidas[0] == saidas[1]
    assert int(saidas[0][1]) > 10_000                     # o texto tem os resultados (não só os cabeçalhos)


# --- A2 (revisão do código, 10/12/2026): ordem pelo nome, pela geometria e pelo conteúdo, nunca pelo id ---------------
def _cargas_exatas(snap) -> dict:
    """{(barra ou nó pela geometria, caso, tipo): lista ordenada das cargas sem ids}: o conteúdo exato de cada carga."""
    geo = {n.id: (round(n.x, 6), round(n.y, 6), round(n.z, 6)) for n in snap.nos}
    barra = {b.id: (tuple(sorted((geo[b.no_i], geo[b.no_j]))), b.tipo) for b in snap.barras}
    saida = defaultdict(list)
    for c in snap.cargas_concentradas:
        saida[(barra[c.barra_id], c.caso, "concentrada")].append((c.posicao, c.forca, c.momento))
    for c in snap.cargas:
        saida[(barra[c.barra_id], c.caso, "distribuida")].append((c.trecho or (), c.q))
    for c in snap.cargas_nodais:
        saida[(geo[c.no], c.caso, "nodal")].append((c.forca, c.momento))
    return {k: sorted(v) for k, v in saida.items()}


def _embaralhar_ids(proj, ed, semente: int) -> None:
    """Ids novos e sorteados para pilares, vigas, lajes e pavimentos (nada no edifício de teste aponta para eles)."""
    import random
    import uuid
    rnd = random.Random(semente)
    for x in [*ed.pilares, *(e for p in ed.pavimentos for e in (*p.vigas, *p.lajes, *p.cargas_pontuais))]:
        x.id = str(uuid.UUID(int=rnd.getrandbits(128), version=4))


@pytest.mark.usefixtures("area_de_carga_nos_eixos")
@pytest.mark.parametrize("ids", ["inversos", 1, 2])
def test_ids_trocados_dao_o_mesmo_resultado_bit_a_bit(ids):
    """A2: com os ids na ordem contrária ou sorteados, as cargas de cada barra (conteúdo exato, sem tolerância) e as
    reações da grelha e do pórtico são IGUAIS às dos ids na ordem dos nomes: nenhuma ordem de geração, de soma ou de
    montagem do solver depende do id. Oráculo: a própria igualdade (o edifício é o mesmo)."""
    saidas = []
    for variante in ("nomes", ids):
        proj, ed, ter = edificio("nomes" if variante == "nomes" or isinstance(variante, int) else variante)
        if isinstance(variante, int):
            _embaralhar_ids(proj, ed, variante)
        g = cg.carregar_grelha(proj, ed, grelha.gerar(proj, ed, ter.id), ter.id)
        p = transferencia.transferir_edificio(proj, ed, cg.carregar_portico(proj, ed, portico.gerar(proj, ed))).portico
        saidas.append((_cargas_exatas(g), _cargas_exatas(p), _reacoes(g), _reacoes(p)))
    for a, b in zip(*saidas, strict=True):
        assert a
        assert a == b


def test_ordem_estavel_nao_usa_o_id():
    from estructo.modelo.ids import ordem_estavel
    a = el.Viga("V1", b=0.2, h=0.5, pontos=[(0.0, 0.0), (4.0, 0.0)])
    b = el.Viga("V1", b=0.2, h=0.5, pontos=[(0.0, 1.0), (4.0, 1.0)])
    a.id, b.id = "z", "a"
    assert sorted([b, a], key=ordem_estavel) == [a, b]          # mesmo nome: a geometria decide, não o id
    c = el.Viga("V0", b=0.2, h=0.5, pontos=[(0.0, 9.0), (4.0, 9.0)])
    c.id = "zz"
    assert sorted([a, b, c], key=ordem_estavel)[0] is c          # o nome vem primeiro


def test_solver_nao_depende_da_ordem_dos_nos_nem_das_cargas_no_snapshot():
    """A2: o mesmo snapshot com nós e cargas em outra ordem dá a mesma solução, bit a bit (o solver monta pela
    geometria dos nós e soma as cargas da barra pelo conteúdo)."""
    from dataclasses import replace

    from estructo.analitico import contrato as ct
    proj, ed, ter = edificio("nomes")
    g = cg.carregar_grelha(proj, ed, grelha.gerar(proj, ed, ter.id), ter.id)
    invertido = ct.com_hash(replace(g, nos=tuple(reversed(g.nos)), cargas=tuple(reversed(g.cargas)),
                                    cargas_concentradas=tuple(reversed(g.cargas_concentradas))))
    for caso in sorted(c.id for c in g.casos):
        r1, r2 = ss.resolver_snapshot(g, caso), ss.resolver_snapshot(invertido, caso)
        assert r1.deslocamentos == r2.deslocamentos
        assert r1.reacoes == r2.reacoes
        assert r1.esforcos == r2.esforcos
