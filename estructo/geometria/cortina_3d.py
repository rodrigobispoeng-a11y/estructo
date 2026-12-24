"""CA3D (pedido do Eng. Rodrigo, 11/12/2026, cartão «Concreto completo, sem solo»): a cortina atirantada completa na
Estrutura 3D do modelo e no IFC. Sem Qt; m, rad.

- CA3D.1: as longarinas (prisma da linha de tirantes abaixo da viga de coroamento, `motor/cortina/tirantes.pecas_linhas`,
  item 8.47i do MuroCalc: seção b × h de `secao_longarina`, da face externa da primeira estaca à da última, entrando
  `EMBUTIMENTO_LONGARINA` na estaca, D-780), os tirantes (barra do sistema pela área, `fundacoes.cortinas.cabeca_tirante`,
  inclinados de α para o solo contido, n = teto(L/s_t) por trecho nas juntas entre estacas, D-780) com o bulbo Ø D_b
  translúcido no trecho ancorado e a cabeça em tamanho real (a mesma do «Ferros em 3D», `colocacao._cabeca_tirante_3d`);
- CA3D.2: a estaca até o pé calculado (`cota_pe` do dimensionamento, gravada no detalhamento da cortina); sem
  detalhamento, o toco de vista da D-458;
- CA3D.4: no trecho livre, a perfuração (Ø do bulbo) e a bainha da barra (bainha corrugada 4061 do catálogo, a mesma do
  tubo de proteção da cabeça), translúcidas; hipótese D-782.

O referencial de cada trecho é o do «Ferros em 3D» (`colocacao.barras_cortina`): X ao longo do trecho a partir do 1º
ponto, Y na espessura com 0 no eixo das estacas e o solo contido para +Y, Z = cota.
"""
from __future__ import annotations

import math

TIPO_LONGARINA = "Longarina"
TIPO_TIRANTE = "Tirante"
TIPO_BULBO = "BulboTirante"
TIPO_PERFURACAO = "PerfuracaoTirante"
TIPO_BAINHA = "BainhaTirante"
TIPO_CABECA = "CabecaTirante"
# peças em malha inclinada: não recortam nem são recortadas em planta e ficam fora dos cortes do edifício
TIPOS_TIRANTE = (TIPO_TIRANTE, TIPO_BULBO, TIPO_PERFURACAO, TIPO_BAINHA, TIPO_CABECA)
LADOS = 16                         # lados dos cilindros do modelo (o «Ferros em 3D» usa mais; aqui, leveza)
COR_PERFURACAO = (0.66, 0.62, 0.54)   # calda de cimento no trecho livre, mais clara e mais transparente que o bulbo
OPACIDADE_PERFURACAO = 0.30
# o bulbo na escala do edifício: mais escuro e menos transparente que o do «Ferros em 3D» (lá a barra está perto e o
# bulbo claro deixa vê-la; aqui, de longe, o claro some contra o fundo)
COR_BULBO = (0.50, 0.48, 0.43)
OPACIDADE_BULBO = 0.70


def _trechos(c):
    from estructo.modelo import cortinas as ct
    return ct._trechos([(float(x), float(y)) for x, y in c.pontos])


def normal_contido(c, a, b) -> tuple[float, float]:
    """Normal em planta do trecho a → b para o lado do solo contido: «Esquerdo» à esquerda do sentido da linha."""
    L = math.hypot(b[0] - a[0], b[1] - a[1])
    ux, uy = (b[0] - a[0]) / L, (b[1] - a[1]) / L
    return (-uy, ux) if c.lado_contido == "Esquerdo" else (uy, -ux)


def cotas_do_pe(edificio, cortina, topo: float) -> dict[int, float]:
    """Cota do pé das estacas de cada trecho (índice 0…) pelo detalhamento gravado da cortina (`aplicacao["cortina"]` do
    detalhe armado, `cortina_desenho.dados_do_trecho`, ou `aplicacao["dados_3d"]` do «IMPOSSÍVEL DIMENSIONAR»). Só vale o
    detalhe feito com a geometria de agora (H, D, topo e número de estacas iguais); o resto fica de fora (toco)."""
    from estructo.modelo import cortinas as ct
    trechos = _trechos(cortina)
    esperado = {}
    for i, (a, b) in enumerate(trechos):
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        try:
            esperado[f"T{i + 1}"] = (i, ct.distribuir(L, cortina.espacamento, cortina.tipologia)["n_vaos"] + 1)
        except ValueError:
            continue
    saida: dict[int, float] = {}
    for doc in getattr(edificio, "documentos", ()) or ():
        ap = getattr(doc, "aplicacao", None) or {}
        d = ap.get("cortina") if isinstance(ap.get("cortina"), dict) else ap.get("dados_3d")
        if not isinstance(d, dict) or d.get("cortina_id") != cortina.id or d.get("pe") is None:
            continue
        i, n = esperado.get(d.get("trecho"), (None, None))
        if i is None or int(d.get("n_estacas", -1)) != n:
            continue
        if (abs(float(d.get("H", -1)) - float(cortina.altura_escavacao)) > 1e-6
                or abs(float(d.get("D", -1)) - float(cortina.diametro)) > 1e-6
                or abs(float(d.get("topo", 1e9)) - topo) > 1e-6):
            continue
        saida[i] = float(d["pe"])
    return saida


def pontas_das_estacas(edificio, cortina, topo: float, ponta_vista: float) -> list[float]:
    """A cota do pé de cada estaca de `cortinas.estacas_em_planta` (mesma ordem): a do trecho calculado; a estaca do
    canto, comum a dois trechos, a mais funda; sem cálculo, `ponta_vista` (toco D-458)."""
    from estructo.modelo import cortinas as ct
    pes = cotas_do_pe(edificio, cortina, topo)
    saida: list[float] = []
    for i, (a, b) in enumerate(_trechos(cortina)):
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        n = len(ct.distribuir(L, cortina.espacamento, cortina.tipologia)["estacoes"])
        pe = pes.get(i, ponta_vista)
        for k in range(n):
            if i > 0 and k == 0:
                saida[-1] = min(saida[-1], pe)            # o canto: a do fim do trecho anterior
                continue
            saida.append(pe)
    if ct.fechada(cortina.pontos):                        # a última é a primeira estaca (linha fechada)
        saida[0] = min(saida[0], saida.pop())
    return saida


def _cilindro(p0, p1, diametro: float, lados: int = LADOS):
    from estructo.colisao import barra3d as b3
    from estructo.colisao.cena import tubo
    return tubo(b3.Barra3D("c", (tuple(p0), tuple(p1)), bitola=diametro * 1000.0), lados=lados)


def _solido(ident, elemento_id, tipo, pav_id, indice, malha, cor, opacidade, volume):
    import numpy as np

    from estructo.geometria.solidos import SolidoMalha
    v = np.asarray(malha.vertices, float)
    x0, y0, z0 = v.min(axis=0)
    x1, y1, z1 = v.max(axis=0)
    x1, y1 = max(x1, x0 + 1e-6), max(y1, y0 + 1e-6)
    return SolidoMalha(ident, elemento_id, tipo, pav_id, indice,
                       ((float(x0), float(y0)), (float(x1), float(y0)), (float(x1), float(y1)), (float(x0), float(y1))),
                       (), float(z0), float(z1), True, tuple(map(tuple, v.tolist())),
                       tuple(map(tuple, np.asarray(malha.triangulos).tolist())),
                       tuple(map(tuple, np.asarray(malha.arestas).tolist())), tuple(cor), float(opacidade),
                       float(volume))


def _local_para_global(malha, origem, u, nc):
    """A malha do referencial do trecho (X = u, Y = nc, Z) no do edifício; com Y espelhado (lado contido à direita), a
    ordem dos triângulos se inverte para as faces continuarem para fora."""
    import numpy as np

    from estructo.colisao import cena as cn
    v = np.asarray(malha.vertices, float)
    g = np.column_stack([origem[0] + v[:, 0] * u[0] + v[:, 1] * nc[0],
                         origem[1] + v[:, 0] * u[1] + v[:, 1] * nc[1], v[:, 2]])
    tri = np.asarray(malha.triangulos)
    if u[0] * nc[1] - u[1] * nc[0] < 0:
        tri = tri[:, ::-1]
    return cn.Malha(g, tri, np.asarray(malha.arestas))


def linhas_do_trecho(cortina, L: float, s: float, n_estacas: int) -> list[dict]:
    """As linhas de tirantes do trecho de comprimento L como em `tirantes.pecas_linhas` (item 8.47i do MuroCalc):
    n = teto(L/s_t), a L/n a partir do meio vão, cada um na junta mais perto (`cortina_desenho.posicoes_nas_juntas`,
    D-780); longarina na linha abaixo do arrasamento (z > h da viga + 1 mm) com a seção padrão de `secao_longarina`
    (b = D da estaca, h = 0,60 m; a linha do modelo não informa outra)."""
    from estructo.aplicacoes.cortina_desenho import posicoes_nas_juntas
    from estructo.fundacoes.cortinas.motor.cortina.tirantes import D_B_DESENHO
    saida = []
    for k, l in enumerate(cortina.linhas_tirante or ()):
        n = max(math.ceil(float(L) / float(l.s_t) - 1e-9), 1)
        pos = [(j + 0.5) * float(L) / n for j in range(n)]
        longarina = ({"b": float(cortina.diametro), "h": 0.60}
                     if float(l.z) > float(cortina.altura_viga) + 1e-3 else None)
        saida.append({"linha": k + 1, "z": float(l.z), "alpha": float(l.alpha), "L_l": float(l.L_l), "L_b": float(l.L_b),
                          "A_s": float(l.A_s) * 1e6, "D_b": float(l.D_b or D_B_DESENHO), "longarina": longarina,
                          "posicoes": posicoes_nas_juntas(pos, s, n_estacas, cortina.tipologia)})
    return saida


def solidos_atirantados(cortina, r, pavimento_id: str, indice: int, topo: float) -> list:
    """Longarinas, tirantes (barra, bulbo, perfuração e bainha do livre) e cabeças da cortina `r` (a leitura da
    ocorrência) com o topo da viga de coroamento em `topo`. Elemento: a cortina."""
    from estructo.aplicacoes.cortina_desenho import face_interna_longarina
    from estructo.colisao import colocacao as co
    from estructo.fundacoes.cortinas import cabeca_tirante as ctir
    from estructo.geometria.solidos import Prisma, _anti_horario
    from estructo.modelo import cortinas as ct
    if not r.linhas_tirante:
        return []
    saida = []
    base = f"{cortina.id}:{pavimento_id}:{indice}"
    D, b = float(r.diametro), float(r.largura_viga)
    for i, (a, bb) in enumerate(_trechos(r)):
        L = math.hypot(bb[0] - a[0], bb[1] - a[1])
        dist = ct.distribuir(L, r.espacamento, r.tipologia)
        u = ((bb[0] - a[0]) / L, (bb[1] - a[1]) / L)
        nc = normal_contido(r, a, bb)

        def plano(t, y, a=a, u=u, nc=nc):
            return (a[0] + t * u[0] + y * nc[0], a[1] + t * u[1] + y * nc[1])
        for lin in linhas_do_trecho(r, L, dist["s"], dist["n_vaos"] + 1):
            zt = topo - lin["z"]
            lg = lin["longarina"]
            yi = face_interna_longarina(D / 2.0)
            if lg:
                # CA3D.1: da face externa da 1ª estaca à da última ((n − 1)·s + D, `cortina_desenho.longarina`),
                # da face interna (EMBUTIMENTO_LONGARINA dentro da estaca, D-780) b para a escavação, centrada na linha
                y0, y1 = yi - lg["b"], yi
                cont = _anti_horario([plano(-D / 2.0, y0), plano(L + D / 2.0, y0), plano(L + D / 2.0, y1),
                                      plano(-D / 2.0, y1)])
                saida.append(Prisma(f"{base}:t{i + 1}:L{lin['linha']}", cortina.id, TIPO_LONGARINA, pavimento_id,
                                    indice, cont, (), zt - lg["h"] / 2.0, zt + lg["h"] / 2.0))
            # a face de onde sai o tirante e a espessura que o tubo de proteção atravessa (`colocacao.barras_cortina`)
            y_face, espessura = (yi - lg["b"], lg["b"]) if lg else (-b / 2.0, b)
            al = lin["alpha"]
            cab, _avisos = ctir.cabeca(lin["A_s"])
            for j, xp in enumerate(lin["posicoes"], start=1):
                nome = f"{base}:t{i + 1}:T{lin['linha']}.{j}"
                geo = co._cabeca_tirante_3d((xp, y_face, zt), al, cab, espessura)
                ponto_local = geo["ponto"]

                def ponto(s_, pl=ponto_local):
                    x, y, z = pl(s_)
                    return (*plano(x, y), z)
                comp = lin["L_l"] + lin["L_b"]
                s_tras = espessura / math.cos(al)
                pecas = [
                    (TIPO_TIRANTE, "barra", ponto(geo["s_barra"]), ponto(comp), cab.d_nominal, co.COR_ACO_CABECA, 1.0),
                    (TIPO_BAINHA, "bainha", ponto(s_tras), ponto(lin["L_l"]), cab.tubo_d, co.COR_TUBO,
                     co.OPACIDADE_TUBO),
                    (TIPO_PERFURACAO, "perfuracao", ponto(s_tras), ponto(lin["L_l"]), lin["D_b"], COR_PERFURACAO,
                     OPACIDADE_PERFURACAO),
                    (TIPO_BULBO, "bulbo", ponto(lin["L_l"]), ponto(comp), lin["D_b"], COR_BULBO, OPACIDADE_BULBO)]
                for tipo, chave, p0, p1, diam, cor, op in pecas:
                    if math.dist(p0, p1) <= 1e-6:
                        continue
                    vol = math.pi * diam * diam / 4.0 * math.dist(p0, p1)
                    saida.append(_solido(f"{nome}:{chave}", cortina.id, tipo, pavimento_id, indice,
                                         _cilindro(p0, p1, diam), cor, op, vol))
                for chave, malha, cor, op in geo["pecas"]:
                    m = _local_para_global(malha, a, u, nc)
                    saida.append(_solido(f"{nome}:{chave}", cortina.id, TIPO_CABECA, pavimento_id, indice, m, cor,
                                         op, _volume_malha(m)))
    return saida


def _volume_malha(m) -> float:
    """Volume da malha fechada pelo teorema da divergência (soma dos tetraedros com a origem)."""
    import numpy as np
    v = np.asarray(m.vertices, float)
    t = np.asarray(m.triangulos)
    if not len(t):
        return 0.0
    a, b, c = v[t[:, 0]], v[t[:, 1]], v[t[:, 2]]
    return float(abs(np.einsum("ij,ij->i", a, np.cross(b, c)).sum()) / 6.0)
