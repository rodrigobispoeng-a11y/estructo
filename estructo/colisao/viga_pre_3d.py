"""PRE.13e (D-3624): a armadura da viga pré-moldada por peça em «Ferros em 3D», no IFC, no Viewer e no Tekla. Sem Qt.

Eixos (m) da peça: origem no canto de baixo, à direita de quem olha da ponta inicial para a final; x ao longo da peça, y na largura (o u da
seção) e z do fundo para cima (o v da seção). O documento guarda as medidas da prancha (`dados`), e `colocar` monta as barras delas.

A prancha dá o lugar de cada barra na seção e na elevação; o que ela não diz é como as barras se acomodam onde se cruzam. Aqui, na ordem:
a barra de canto assenta na dobra do estribo; o gancho que encontra outro na ponta fica atrás dele; o laço passa por dentro dos ganchos e,
na altura, entre as barras; o estribo da mesa encosta no da alma. A quantidade de cada posição tem de ser a da prancha."""
from __future__ import annotations

import math
from dataclasses import dataclass

from estructo.colisao import alca_3d as a3
from estructo.colisao import barra3d as b3
from estructo.colisao import hospedeiro as hp
from estructo.desenho.barra import pino_minimo
from estructo.geometria.poligonos import distancia_ponto_segmento
from estructo.vigas import gancho_na_secao as gs

PASSO = 0.0002                          # m, das procuras de lugar
PASSO_DA_ALTURA = 0.001                 # m, da procura de outra altura para o laço
NA_DOBRA = 0.03                         # m, o mais que uma barra entra para assentar na dobra do estribo
DESVIO_DO_LACO = 0.035                  # m, o mais que um laço sobe ou desce para passar entre as barras
SOBE_SOBRE_A_ABA = 0.085                # m, o mesmo onde não há vão até ali: o laço passa por cima do ramo do estribo da aba (PRE.23s)
ENCOSTA = 0.001                         # m, o que a nervura do laço entra na da barra em que ele encosta, no vão justo entre duas camadas
FECHA_O_LACO = 0.005                    # m, o mais que a perna do laço entra antes de ele procurar outra altura (PRE.23h)
ALCA_DESCE = 0.020                      # m, o mais que a alça desce além da prancha para passar sob o estribo da mesa (PRE.23r)
AFASTA_ESTRIBO = 0.25                   # m, o mais que um estribo sai do lugar para não cruzar outro nem os ganchos (0,10 até a PRE.23s)
MESMO = 1e-6


# --- o que o documento guarda -----------------------------------------------------------------------------------------------
def dados(pr) -> dict:
    """Do `viga_pre_moldada_desenho._Prancha` já desenhado, em tipos simples."""
    from estructo.aplicacoes import viga_pre_moldada_desenho as vd
    from estructo.geometria import vista_3d_peca as v3
    from estructo.vigas import peca_unica as pv
    a, c, peca = pr.a, pr.c, pr.p.peca
    s, cob = c.secao, c.cobrimento
    saida = {"nome": peca.nome, "comprimento": round(pr.comprimento, 6), "cobrimento": cob, "altura_do_estribo": round(pr.estribo_ate, 6),
             "volume": round(sum(t.area * (t.s1 - t.s0) for t in peca.trechos), 6), "eixo": sum(s.alma) / 2.0, "estribo_mm": a.estribo_mm,
             "trechos": [[t.s0, t.s1, [list(p) for p in t.poligono]] for t in peca.trechos],
             "capa": [list(f) for f in c.capa.faixas] if c.capa else []}
    x = getattr(getattr(a, "icamento", None), "dispositivo", None)
    if x is not None:                                                   # só a peça do modelo tem; a nervura do painel π leva as dele
        pontas = [next(t for t in peca.trechos if t.s0 - MESMO <= s <= t.s1 + MESMO) for s in (c.alca, pr.comprimento - c.alca)]
        saida["alca"] = {"lugar": c.alca, "phi": x.phi, "desce": x.desce, "perna": x.perna, "altura": pr.altura,
                         "na_largura": [round(v3.lugar_da_alca(peca, t), 6) for t in pontas]}
    saida["barras"] = [{"phi": itens[0][0].phi, "aco": itens[0][0].aco, "em_cima": em_cima, "desde": desde, "lugares": [list(q) for q in lugares],
                        "itens": [[p.numero, reto, e, f, inicio] for p, reto, e, f, inicio in itens]}
                       for itens, _n, em_cima, _rotulo, desde, lugares in pr.longitudinais]
    saida["faixas"] = [[f.s0, f.s1, f.quantidade, f.largura, pr.estribos[f.largura].numero, pr.estribos[f.largura].aco] for f in a.faixas]
    mesas = []
    for m, pos in pr.mesas:
        s0, s1 = (0.0, 0.0) if m.onde == "cima" else pr.corpo
        misula = pv.mesa_com_misula(s, m.onde)
        linha = vd._linha_da_mesa(c, m.onde)[0]
        mesas.append({"marca": pos.numero, "phi": m.phi, "aco": pos.aco, "misula": misula, "linha": [list(p) for p in (linha if misula else linha[:4])],
                      "s0": s0 + cob, "s1": pr.comprimento - s1 - cob, "quantidade": m.quantidade})
    saida["mesas"] = mesas
    saida["pontas"] = [_da_ponta(pr, k) for k in (0, 1)]
    quantas: dict[int, int] = {}
    for o in pr.d.objetos:
        if o.ferro is not None:
            quantas[o.ferro.marca] = quantas.get(o.ferro.marca, 0) + int(o.ferro.quantidade)
    saida["quantidades"] = [[n, q] for n, q in sorted(quantas.items())]
    return saida


def _da_ponta(pr, k: int) -> dict:
    from estructo.aplicacoes import viga_pre_moldada_desenho as vd
    from estructo.vigas import peca_unica as pv
    from estructo.vigas import ponta_pre_moldada as pt
    ponta, cob, topo = pr.a.pontas[k], pr.c.cobrimento, pr.estribo_ate - pr.c.cobrimento
    dente = ponta.dados.dente
    posicoes = vd.posicoes_da_ponta(ponta, pr.pos, vd.medidas_dos_estribos(ponta, cob, pr.estribo_ate, pr.c.acima))
    trecho = pr.p.peca.trechos[-k]
    lacos = []
    for nome in ("tirante", "adicionais", "costura"):           # os que o cálculo mais pede escolhem o lugar primeiro
        x = getattr(ponta, nome)
        if x is not None:
            lacos.append({"peca": nome, "marca": posicoes[nome].numero, "aco": posicoes[nome].aco, "phi": x.phi, "pino": pt.pino_do_laco(x),
                          "perna": x.perna_cm / 100.0, "largura": x.largura_cm / 100.0, "alturas": list(x.y),
                          "desde": (dente[0] if dente and nome == "adicionais" else 0.0) + cob})
    verticais = []
    lugares = vd.lugares_dos_verticais(ponta)
    for nome, largura in zip(("estribos", "suspensao"), ponta.larguras_dos_estribos):
        x = getattr(ponta, nome)
        if x is not None:
            base = (pr.altura - dente[1] if dente and nome == "estribos" else 0.0) + cob
            verticais.append({"marca": posicoes[nome].numero, "aco": posicoes[nome].aco, "phi": x.phi, "largura": largura - 2 * cob,
                              "z0": base, "z1": topo, "lugares": lugares[nome]})
    u0 = min(u for u, _v in trecho.poligono)
    return {"eixo": u0 + sum(pv.secao_da_peca(trecho.poligono, pr.c.secao.forma).alma) / 2.0, "lacos": lacos, "verticais": verticais}


# --- o concreto -------------------------------------------------------------------------------------------------------------
def concreto(d: dict) -> list[hp.Prisma]:
    """A peça e a capa em prismas convexos, para o vizinho abrir a face entre eles (`colisao.hospedeiro`)."""
    alturas = sorted({round(v, 6) for *_s, contorno in d["trechos"] for _u, v in contorno})
    faixas: list[list] = []                                             # [s0, s1, contorno]
    for s0, s1, contorno in d["trechos"]:
        for v0, v1 in zip(alturas, alturas[1:]):
            a, b = _largura(contorno, v0 + 1e-7), _largura(contorno, v1 - 1e-7)
            if a is None or b is None:
                continue
            q = tuple((round(u, 6), v) for u, v in ((a[0], v0), (a[1], v0), (b[1], v1), (b[0], v1)))
            igual = next((f for f in faixas if f[2] == q and abs(f[1] - s0) < MESMO), None)
            if igual is not None:
                igual[1] = s1
            else:
                faixas.append([s0, s1, q])
    faixas += [[0.0, d["comprimento"], ((u0, v0), (u1, v0), (u1, v1), (u0, v1))] for u0, u1, v0, v1 in d["capa"]]
    return [hp.Prisma(f"{d['nome']}{f':{k}' if k else ''}", q, s1 - s0, origem=(s0, 0.0, 0.0), eixo_u=(0.0, 1.0, 0.0), eixo_v=(0.0, 0.0, 1.0),
                      cobrimento=d["cobrimento"], papel="viga") for k, (s0, s1, q) in enumerate(faixas)]


def _largura(contorno, v: float) -> tuple[float, float] | None:
    us = [ua + (ub - ua) * (v - va) / (vb - va) for (ua, va), (ub, vb) in zip(contorno, (*contorno[1:], contorno[0])) if (va - v) * (vb - v) < 0.0]
    return (min(us), max(us)) if us else None


# --- as barras --------------------------------------------------------------------------------------------------------------
def _diametro(phi: float) -> float:
    """m, com as nervuras."""
    return b3.diametro_envolvente(phi) / 1000.0


@dataclass(frozen=True)
class _Gancho:
    id: str
    u0: float
    u1: float
    z0: float
    z1: float
    meia: float                         # m, meia espessura com as nervuras
    dentro: float                       # m da ponta da peça à face de dentro
    barra: tuple[float, float]          # (u, z) do trecho reto
    fim: tuple[float, float]            # (u, z) da ponta
    raio: float                         # m, da dobra, no eixo

    def na_curva(self, us, zs, junta: float) -> float:
        """m além da face do gancho até onde a dobra avança, na altura (ou no lado) da barra que ocupa `us` × `zs`; `junta`: a distância
        entre os eixos que não se tocam."""
        fora = max(max(de - a, a - ate, 0.0) for a, (de, ate) in zip(self.barra, (us, zs)))
        livre = self.raio - junta
        return self.raio - math.sqrt(max(livre * livre - max(self.raio - fora, 0.0) ** 2, 0.0)) - junta if fora < self.raio else 0.0

    def dobra_no_ramo(self, ramo, junta: float) -> float:
        """m além da face do gancho até onde a dobra avança junto do `ramo` ((u, z), (u, z)) de um estribo; `junta`: a distância entre os eixos que não
        se tocam."""
        reto, avanca = math.dist(self.barra, self.fim), 0.0
        for k in range(41):
            t = self.raio * k / 40.0                                    # m, do trecho reto da barra, ao longo do gancho
            perto = distancia_ponto_segmento(tuple(p + (q - p) * t / reto for p, q in zip(self.barra, self.fim)), *ramo)
            if perto < junta:
                eixo = self.raio - math.sqrt(self.raio ** 2 - (self.raio - t) ** 2)
                avanca = max(avanca, eixo + math.sqrt(junta * junta - perto * perto) - junta)
        return avanca


class _Montagem:
    def __init__(self, d: dict):
        self.d, self.barras, self.contatos, self.vezes = d, [], set(), {}
        self.L, self.cob, self.eixo = d["comprimento"], d["cobrimento"], d["eixo"]
        self.da_alma: list[tuple] = []                                  # (x, eixo na seção, marca, φ, aço)
        self.das_mesas: list[tuple] = []                                # (dados, eixo na seção)
        self.formas: list[tuple[float, float, list]] = []               # (x0, x1, cápsulas no plano da seção) de cada estribo diferente
        self.ganchos: tuple[list[_Gancho], list[_Gancho]] = ([], [])    # por ponta
        self.retas: list[tuple] = []                                    # (u, z, φ, x0, x1, id) dos trechos retos

    def nova(self, marca: int, pontos, phi: float, aco: str, **campos) -> b3.Barra3D:
        self.vezes[marca] = self.vezes.get(marca, 0) + 1
        self.barras.append(b3.Barra3D(f"N{marca}#{self.vezes[marca]}", tuple(pontos), bitola=phi, aco=aco, marca=marca, elemento=self.d["nome"],
                                      **campos))
        return self.barras[-1]

    # --- estribos
    def planos(self) -> None:
        """Os estribos e as formas deles na seção, antes de escolher o lugar exato de cada um ao longo da peça."""
        d, c, topo = self.d, self.cob, self.d["altura_do_estribo"] - self.cob
        for s0, s1, n, largura, marca, aco in d["faixas"]:
            anel = _anel(self.eixo, largura / 2 - c, c, topo, d["estribo_mm"])
            self.da_alma += [(s0 + (s1 - s0) * (i + 0.5) / n, anel, marca, d["estribo_mm"], aco) for i in range(n)]
        for ponta, final in zip(d["pontas"], (False, True)):
            for v in ponta["verticais"]:
                anel = _anel(ponta["eixo"] if v["z0"] > c + MESMO else self.eixo, v["largura"] / 2, v["z0"], v["z1"], v["phi"])
                for i, s in enumerate(v["lugares"]):
                    s += v["phi"] / 2000.0 * (3 if i == 0 else 1)       # o primeiro, com lugar para o gancho dele dentro do cobrimento
                    self.da_alma.append((self.L - s if final else s, anel, v["marca"], v["phi"], v["aco"]))
        por_forma: dict[tuple, list[float]] = {}
        for x, anel, _marca, phi, aco in self.da_alma:
            por_forma.setdefault((tuple(anel), phi, aco, True), []).append(x)
        for m in d["mesas"]:
            linha = _para_dentro(m["linha"], m["phi"] / 2000.0, self.eixo) if m["misula"] else _anel_de(m["linha"], m["phi"])
            self.das_mesas.append((m, linha))
            por_forma[tuple(linha), m["phi"], m["aco"], not m["misula"]] = [m["s0"], m["s1"]]
        for (linha, phi, aco, fechada), xs in por_forma.items():
            b = b3.Barra3D("", tuple((0.0, u, z) for u, z in linha), bitola=phi, aco=aco, uso="estribo", papel="estribo", fechada=fechada)
            lados = [((k.a[1], k.a[2]), (k.b[1], k.b[2]), k.raio) for k in b3.capsulas(b, envolvente=False)]
            self.formas.append((min(xs), max(xs), lados))

    def estribos(self) -> None:
        postos: list[tuple[float, float]] = []                          # (x, φ)
        for x, anel, marca, phi, aco in sorted(self.da_alma, key=lambda e: min(e[0], self.L - e[0])):
            x = self.lugar_do_estribo(x, anel, phi, postos, _diametro(phi))    # os ganchos dele ocupam mais um φ ao lado
            postos.append((x, phi))
            self.nova(marca, [(x, u, z) for u, z in anel], phi, aco, uso="estribo", papel="estribo", fechada=True)
        mesas: list[tuple] = []                                         # (linha, φ, os x) de cada mesa já posta
        for m, linha in self.das_mesas:
            passo, folga = (m["s1"] - m["s0"]) / m["quantidade"], _diametro(m["phi"])
            meia = folga / 2 if m["misula"] else 0.0                    # as duas caudas se cruzam: uma de cada lado do plano
            # na alma baixa as caudas das duas mesas se encontram: uma fica ao lado da outra
            ao_lado = [(o, (folga + _diametro(p)) / 2) for outra, p, xs in mesas if _se_encontram(outra, linha, (folga + _diametro(p)) / 2) for o in xs]
            mesas.append((linha, m["phi"], []))
            lugares: dict[int, float] = {}
            for i in sorted(range(m["quantidade"]), key=lambda i: min(i, m["quantidade"] - 1 - i)):     # das pontas, onde estão os ganchos, para o meio
                vizinhos = [(o, 2 * folga) for o in lugares.values()]   # com as caudas ou os ganchos, cada um ocupa dois φ
                lugares[i] = self.lugar_do_estribo(m["s0"] + passo * (i + 0.5), linha, m["phi"], postos, folga, [*ao_lado, *vizinhos])
            for _i, x in sorted(lugares.items()):
                mesas[-1][2].append(x)
                pontos = [(x + (meia if 2 * k >= len(linha) else -meia), u, z) for k, (u, z) in enumerate(linha)]
                self.nova(m["marca"], pontos, m["phi"], m["aco"], uso="estribo", papel="estribo", fechada=not m["misula"])

    def lugar_do_estribo(self, x: float, linha, phi: float, postos, folga: float, ao_lado=()) -> float:
        """O mais perto de `x` em que o estribo não cruza os `postos` [(x, φ)] nem os ganchos que atravessam os ramos dele. `ao_lado`: [(x, m entre os
        eixos)] dos estribos da outra mesa cujas caudas ele encontra."""
        lados, meia = list(zip(linha, (*linha[1:], linha[0]))), _diametro(phi) / 2
        cruza = self.fora_da_secao(linha, meia)
        for k in (0, 1):
            da_ponta = x if k == 0 else self.L - x
            for g in self.ganchos[k]:
                junta = g.meia + meia
                cruzados = [q for q in lados if gs.entre_segmentos(g.barra, g.fim, *q) < junta / b3.FATOR_ENVOLVENTE - MESMO]
                if cruzados and abs(g.dentro - da_ponta) < 2 * AFASTA_ESTRIBO:
                    # a dobra ainda ocupa o lugar atrás do gancho onde o ramo passa perto da barra (PRE.23s)
                    dobra = max(g.dobra_no_ramo(q, junta) for q in lados)
                    de, ate = g.dentro - 2 * g.meia - _FOLGA - meia, g.dentro + _FOLGA + meia + dobra
                    cruza.append((de, ate) if k == 0 else (self.L - ate, self.L - de))
        junto = [(o, meia + _diametro(p) / 2 + folga - MESMO) for o, p in postos if abs(o - x) < 2 * AFASTA_ESTRIBO]
        junto += [(o, entre - MESMO) for o, entre in ao_lado if abs(o - x) < 2 * AFASTA_ESTRIBO]
        for k in range(int(AFASTA_ESTRIBO / PASSO) + 1):
            for v in (x + k * PASSO, x - k * PASSO):
                if self.cob + meia <= v <= self.L - self.cob - meia and all(abs(v - o) >= d for o, d in junto) and \
                        not any(a < v < b for a, b in cruza):
                    return v
        return x

    def fora_da_secao(self, linha, meia: float) -> list[tuple[float, float]]:
        """Os trechos de x em que o estribo não pode ficar: onde a seção não o contém e, ao lado, a menos do cobrimento dessa face (PRE.23q)."""
        return [(s0 - self.cob - meia, s1 + self.cob + meia) for s0, s1, contorno in self.d["trechos"] if not _contem(contorno, linha)]

    def pode_ficar(self, b: b3.Barra3D, x: float) -> bool:
        """O estribo `b`, levado para `x`, tem o cobrimento das pontas e das faces do dente?"""
        meia = _diametro(b.bitola) / 2
        return self.cob + meia <= x <= self.L - self.cob - meia and not any(p < x < q for p, q in self.fora_da_secao([(u, z) for _x, u, z in b.pontos], meia))

    def na_dobra(self, u: float, z: float, phi: float, x0: float, x1: float, sobe: tuple, senao: tuple = (), livre=None) -> tuple[float, float]:
        """O lugar da barra que assenta na dobra dos estribos por onde ela passa. `sobe`: os sentidos em z que ela pode tomar ao sair do
        canto, +1, -1 ou 0; sem lugar neles, os de `senao`. `livre`: se o lugar (u, z) serve também fora dos estribos; sem nenhum assim, não conta."""
        lados = self.lados(x0, x1)
        para = -_sinal(u - self.eixo)
        primeiro = None
        # na aba, a barra junto da perna do estribo da alma também pode ficar do lado de fora dela (PRE.23s)
        for lado, sentidos in ((para, sobe), (para, senao), (-para, (0.0,) if livre else ())):
            for k in range(int(NA_DOBRA / PASSO) + 1):
                for dz in sentidos:
                    p = u + lado * k * PASSO, z + dz * k * PASSO
                    if _cabe(p, phi, lados):
                        if livre is None or livre(p):
                            return p
                        primeiro = primeiro or p
        return primeiro or (u, z)

    def livre_das_barras(self, phi: float, x0: float, x1: float):
        """O teste do lugar (u, z) de uma barra reta: tem o cobrimento da seção do meio da barra e não entra nas barras já postas (PRE.23s)."""
        meia = _diametro(phi) / 2
        postas = [((u, z), meia + _diametro(p) / 2) for u, z, p, a, b, _i in self.retas if a < x1 and b > x0]
        contorno, folga = self.contorno((x0 + x1) / 2), self.cob + phi / 2000.0 - MESMO
        faces = list(zip(contorno, (*contorno[1:], contorno[0])))
        return lambda p: gs.dentro(contorno, p) and all(distancia_ponto_segmento(p, *f) >= folga for f in faces) and \
            all(math.dist(p, q) >= junta - MESMO for q, junta in postas)

    def lados(self, x0: float, x1: float) -> list[tuple]:
        """As cápsulas, no plano da seção, dos estribos entre `x0` e `x1`."""
        return [q for a, b, lista in self.formas if a < x1 and b > x0 for q in lista]

    # --- barras da viga
    def longitudinais(self) -> None:
        altura = max(v for *_s, contorno in self.d["trechos"] for _u, v in contorno)
        # de baixo antes, da camada da face para dentro e, na camada, das de fora para as do meio; depois as retas
        lista = [(g, u, z) for g in self.d["barras"] for u, z in g["lugares"]]
        ordem = {False: 0, True: 1, None: 2}
        lista.sort(key=lambda x: (ordem[x[0]["em_cima"]], round(x[2] if not x[0]["em_cima"] else altura - x[2], 4), -abs(x[1] - self.eixo)))
        lista = self.na_ordem_dos_ganchos(lista)
        colunas: dict[tuple, list] = {}                                 # (em cima, u) → [camadas, quanto a de canto saiu do lugar em z]
        for g, u, _z in lista:
            colunas.setdefault((g["em_cima"], round(u, 4)), [0, 0.0])[0] += 1
        for g, u0, z0 in lista:
            cima, itens, phi, coluna = g["em_cima"], g["itens"], g["phi"], colunas[g["em_cima"], round(u0, 4)]
            sobe = 0.0 if cima is None else -1.0 if cima else 1.0
            x0, x1 = g["desde"], g["desde"] + itens[-1][4] + itens[-1][1] / 100.0
            u, z = self.na_dobra(u0, z0 + coluna[1], phi, x0, x1, (sobe,) if sobe else (1.0, -1.0),
                                 (0.0, -sobe) if sobe else (),      # a segunda camada sob a diagonal do estribo da mesa (PRE.23r)
                                 self.livre_das_barras(phi, x0, x1))
            if sobe:
                coluna[1] = z - z0
            anterior = None
            for n, (marca, reto, e, f, inicio) in enumerate(itens):
                # a emendada começa encostada na outra e volta ao lugar 1:6 depois dela, como na viga moldada no local
                ao_lado, de = None, g["desde"] + inicio
                if anterior is not None:
                    lados = self.lados(de, anterior.pontos[-1][0])
                    ao_lado = self.ao_lado(u, z, phi, sobe or 1.0, [q for q in g["lugares"] if q != [u0, z0]], lados)
                b = self.reta(marca, phi, g["aco"], u, z, de, de + reto / 100.0, e / 100.0 * sobe, f / 100.0 * sobe,
                              (*ao_lado, anterior.pontos[-1][0]) if ao_lado else None)
                if anterior is not None:
                    self.contatos.add(frozenset((anterior.id, b.id)))
                anterior = b

    def na_ordem_dos_ganchos(self, lista) -> list:
        """A mesma lista, com as barras de cada camada na ordem em que o gancho de nenhuma encontra as já postas: as seguintes param atrás dele. Na aba o
        gancho deitado passa pelas vizinhas, e a barra que só tem esse jeito vai antes delas (PRE.23s)."""
        camadas: dict[tuple, list] = {}
        for x in lista:
            camadas.setdefault((x[0]["em_cima"], round(x[2], 4)), []).append(x)
        saida = []
        for (cima, _z), resta in camadas.items():
            if cima is None:
                saida += resta
                continue
            junta = max(_diametro(x[0]["phi"]) for x in resta)
            saida += [resta[k] for k in gs.ordem([x[1:] for x in resta], [self.direcoes_dos_ganchos(*x) for x in resta], junta)[0]]
        return saida

    def direcoes_dos_ganchos(self, g: dict, u: float, z: float) -> list[list]:
        """Em cada ponta da peça em que a barra tem gancho, os fins dele que cabem no concreto."""
        r, sobe, itens = g["phi"] / 2000.0, -1.0 if g["em_cima"] else 1.0, g["itens"]
        pontas = ((g["desde"], itens[0][2]), (g["desde"] + itens[-1][4] + itens[-1][1] / 100.0, itens[-1][3]))
        return [gs.direcoes(self.contorno(x), u, z, dobra / 100.0 - r, self.cob + r, -(_sinal(u - self.eixo) or 1.0), sobe) for x, dobra in pontas if dobra]

    def contorno(self, x: float):
        """O da seção a `x` m da ponta inicial."""
        return next(q for s0, s1, q in self.d["trechos"] if s0 - MESMO <= x <= s1 + MESMO)

    def ao_lado(self, u: float, z: float, phi: float, sobe: float, vizinhas, lados) -> tuple[float, float]:
        """O lugar da barra emendada, encostada na outra: para dentro da seção ou para o meio dela, onde não entra nos estribos (`lados`) e, entre os
        dois, o mais longe das vizinhas."""
        f = phi / 1000.0
        return max(((u, z + sobe * f), (u - (_sinal(u - self.eixo) or 1.0) * f, z)),
                   key=lambda p: (_cabe(p, phi, lados), min([1.0, *(math.dist(p, q) for q in vizinhas)])))

    def reta(self, marca, phi, aco, u, z, de, ate, e, f, emenda=None) -> b3.Barra3D:
        """De face a face das pontas `de` e `ate`; `e` e `f`, as dobras com sinal, deitadas para o meio da peça onde não cabem em pé. A ponta
        que encontra um gancho para antes dele. `emenda`: (u, z) no traspasse com a barra anterior e o x em que ela acaba."""
        r, pontas, atras = phi / 2000.0, [], []
        for k, (x, dobra) in enumerate(((de, e), (self.L - ate, f))):
            fim = self.fim_do_gancho(k, x + r, u, z, dobra, phi) if dobra else (u, z)
            recuo, de_quem = self.depois_dos_ganchos(k, sorted((u, fim[0])), sorted((z, fim[1])), phi, x)
            atras += de_quem
            pontas.append((recuo + (r if dobra else 0.0), fim if dobra else None))
        a, b = pontas[0][0], self.L - pontas[1][0]
        comeco = [(a, u, z)]
        if emenda is not None:
            uu, zz, fim = emenda
            comeco = [(a, uu, zz), (fim + 2 * r, uu, zz), (fim + 2 * r + 6 * 2 * r, u, z)]
        pontos = [*([(a, *pontas[0][1])] if e else []), *comeco, (b, u, z), *([(b, *pontas[1][1])] if f else [])]
        barra = self.nova(marca, pontos, phi, aco)
        self.retas.append((u, z, phi, a, b, barra.id))
        for k, (x, fim) in enumerate(pontas):
            if fim is not None:
                (u0, u1), (z0, z1) = sorted((u, fim[0])), sorted((z, fim[1]))
                self.ganchos[k].append(_Gancho(barra.id, u0, u1, z0, z1, _diametro(phi) / 2, x + r, (u, z), fim,
                                                self.raio(phi, aco)))
        self.contatos |= {frozenset((barra.id, g)) for g in atras}      # um gancho encosta no outro
        return barra

    @staticmethod
    def raio(phi: float, aco: str) -> float:
        return ((pino_minimo(phi, aco) or 5.0 * phi) + phi) / 2000.0

    def fim_do_gancho(self, ponta: int, x: float, u: float, z: float, dobra: float, phi: float) -> tuple[float, float]:
        """(u, z) da ponta do gancho: em pé e, onde não cabe no concreto ou encontra outra barra (a aba, a mesa), deitado o que for preciso
        para o meio da peça."""
        reto, para = abs(dobra) - phi / 2000.0, -(_sinal(u - self.eixo) or 1.0)
        x = x if ponta == 0 else self.L - x
        contorno = self.contorno(x)
        outras = [((a, b), (_diametro(p) + _diametro(phi)) / 2) for a, b, p, x0, x1, _i in self.retas if x0 - 0.10 < x < x1 + 0.10]
        fins = [fim for fim in gs.direcoes(contorno, u, z, reto, self.cob + phi / 2000.0, para, _sinal(dobra))
                if all(distancia_ponto_segmento(p, (u, z), fim) >= junta for p, junta in outras)]
        if fins:
            # o deitado fica entre os ramos do estribo da mesa quando pode, e o estribo não precisa sair do lugar por ele
            deitado = abs(fins[0][1] - z) < reto / 2
            ramos = [v for m in self.d["mesas"] if not m["misula"] for v in _deitadas(m)] if deitado else []
            return next((fim for fim in fins if abs(fim[1] - z) < reto / 2 and all(
                (v - fim[1]) * (v - z) > 0.0 and min(abs(v - fim[1]), abs(v - z)) >= _diametro(phi) / 2 + _diametro(self.d["mesas"][0]["phi"]) / 2 for v in ramos)),
                fins[0]) if ramos else fins[0]
        cob = self.cob + phi / 2000.0 - 0.002                           # sem lugar, até 2 mm dentro do cobrimento, e o verificador aponta
        for graus in range(90, -1, -10):
            g = math.radians(graus)
            fim = u + para * reto * math.cos(g), z + math.copysign(reto * math.sin(g), dobra)
            passa = [(u + (fim[0] - u) * t, z + (fim[1] - z) * t) for t in (0.4, 0.6, 0.8, 1.0)]
            dentro = all((q := _largura(contorno, v + dz)) is not None and q[0] + cob <= w <= q[1] - cob for w, v in passa for dz in (-cob, 0.0, cob))
            if dentro and all(distancia_ponto_segmento(p, (u, z), fim) >= junta for p, junta in outras):
                return fim
        return u, z + dobra - math.copysign(phi / 2000.0, dobra)

    def depois_dos_ganchos(self, ponta: int, us, zs, phi: float, x: float) -> tuple[float, list[str]]:
        """(m da ponta da peça à face da barra que ocupa ali `us` × `zs`, atrás dos ganchos já postos; as barras deles)."""
        meia, atras = _diametro(phi) / 2, []
        for g in sorted(self.ganchos[ponta], key=lambda g: g.dentro):
            m = g.meia + meia + _FOLGA
            if g.u0 - m < us[1] and us[0] < g.u1 + m and g.z0 - m < zs[1] and zs[0] < g.z1 + m:
                atras.append(g.id)
                x = max(x, g.dentro + _FOLGA + g.na_curva(us, zs, g.meia + meia))
        return x, atras

    # --- laços das pontas
    def lacos(self) -> None:
        for k, ponta in enumerate(self.d["pontas"]):
            postos: list[tuple[float, float]] = []                      # (z, meia espessura) dos laços desta ponta, com a flecha das cordas
            for x in ponta["lacos"]:
                de, ate = x["desde"], x["desde"] + x["perna"]
                xa, xb = (de, ate) if k == 0 else (self.L - ate, self.L - de)
                m0 = x["largura"] / 2 - x["phi"] / 2000.0
                na_frente = [(z, phi, i) for u, z, phi, a, b, i in self.retas if a < xb and b > xa and abs(u - ponta["eixo"]) < m0 + _diametro(phi)]
                na_frente += [(z, m["phi"], "") for m in self.d["mesas"] for z in _deitadas(m) if m["s0"] < xb and m["s1"] > xa]
                for n, z in enumerate(x["alturas"]):
                    u, de_baixo = ponta["eixo"] + m0, x["peca"] != "costura" and n == 0
                    if de_baixo:                                        # o de baixo assenta na dobra, ou logo acima da barra que está nela
                        u, z = self.na_dobra(u, z, x["phi"], xa, xb, (1.0,))
                    sentidos, outras = (1.0,) if de_baixo else (1.0, -1.0), [*((v, _diametro(p) / 2) for v, p, _i in na_frente), *postos]
                    u, z = self.na_alma(u, _altura_livre(z, x["phi"], outras, sentidos), x["phi"], xa, xb, outras, sentidos)
                    postos.append((z, _diametro(x["phi"]) / 2 + 2 * b3.ERRO_CORDA))
                    r = x["phi"] / 2000.0
                    m = max(u - ponta["eixo"], min(m0, 2 * r))         # as pernas nunca se fecham uma na outra: sem lugar, o verificador aponta
                    a, atras = self.depois_dos_ganchos(k, (ponta["eixo"] - m, u), (z, z), x["phi"], de)
                    pontos = [(s if k == 0 else self.L - s, ponta["eixo"] + v, z)
                              for s, v in ((a + x["perna"], -m), (a + r, -m), (a + r, m), (a + x["perna"], m))]
                    b = self.nova(x["marca"], pontos, x["phi"], x["aco"], papel="laco", pino=min(x["pino"], 0.98 * (2000.0 * m - x["phi"])))
                    # onde o vão entre as camadas é o do laço, ele encosta nas barras
                    encosta = [i for v, p, i in na_frente if i and abs(v - z) < (_diametro(x["phi"]) + _diametro(p)) / 2 - MESMO]
                    self.contatos |= {frozenset((b.id, g)) for g in (*atras, *encosta)}

    def na_alma(self, u: float, z: float, phi: float, xa: float, xb: float, outras, sentidos) -> tuple[float, float]:
        """(u, z) da perna do laço que assenta na dobra dos estribos. Onde uma diagonal do estribo da mesa passa
        na altura dele, a perna entraria até o meio da alma: aí o laço sobe ou desce até a altura mais perto em que ela quase não entra ou, sem
        essa, à que entra menos."""
        lados, melhor = self.lados(xa, xb), None                        # `na_dobra` devolve o próprio lugar quando não acha outro
        primeira = q = self.na_dobra(u, z, phi, xa, xb, (0.0,))
        if _cabe(q, phi, lados):
            if abs(u - q[0]) <= FECHA_O_LACO:
                return q
            melhor = q
        for k in range(1, round(DESVIO_DO_LACO / PASSO_DA_ALTURA) + 1):
            for lado in sentidos:
                v = z + lado * k * PASSO_DA_ALTURA
                if any(abs(v - o) < _diametro(phi) / 2 + meia - MESMO for o, meia in outras):
                    continue
                q = self.na_dobra(u, v, phi, xa, xb, (0.0,))
                if not _cabe(q, phi, lados):
                    continue
                if abs(u - q[0]) <= FECHA_O_LACO:
                    return q
                if melhor is None or abs(u - q[0]) < abs(u - melhor[0]):
                    melhor = q
        return melhor or primeira

    def com_as_alcas(self, lugares, medidas) -> list[b3.Barra3D]:
        """As barras e as alças. Onde nem a alça nem o estribo da mesa têm para onde ir, a alça desce mais uns milímetros e passa sob a diagonal dele."""
        no_lugar = None
        for k in range(round(ALCA_DESCE / 0.001) + 1):
            alca = {**self.d["alca"], "desce": self.d["alca"]["desce"] + k * 0.001}
            alcas = a3.colocar(alca, lugares, *medidas, self.barras, self.d["nome"])
            barras = a3.afastar_estribos(alcas, self.barras, self.L, self.contatos, self.pode_ficar)
            if not a3.encontram(alcas, barras, self.contatos):
                return [*barras, *alcas]
            no_lugar = no_lugar or [*barras, *alcas]
        return no_lugar

    def encostos(self) -> None:
        """O laço passa por dentro dos estribos e encosta neles."""
        lacos = [b.id for b in self.barras if b.papel == "laco"]
        self.contatos |= {frozenset((a, b.id)) for a in lacos for b in self.barras if b.papel == "estribo"}


_FOLGA = 0.003                                                          # m, entre o gancho e a barra que fica atrás dele


def _se_encontram(linha, outra, junta: float) -> bool:
    """Os estribos de mesa abertos `linha` e `outra`, no mesmo plano, passam a menos de `junta` um do outro?"""
    return any(gs.entre_segmentos(a, b, c, d) < junta - MESMO for a, b in zip(linha, linha[1:]) for c, d in zip(outra, outra[1:]))


def _cabe(p, phi: float, lados) -> bool:
    """A barra em `p` (u, z) não entra em nenhum estribo?"""
    return all(distancia_ponto_segmento(p, a, b) >= raio + phi / 2000.0 + b3.ERRO_CORDA - MESMO for a, b, raio in lados)


def _sinal(v: float) -> float:
    return 0.0 if abs(v) < MESMO else math.copysign(1.0, v)


def _anel(eixo: float, meia: float, z0: float, z1: float, phi: float) -> list[tuple[float, float]]:
    """O eixo do estribo fechado de medidas externas `meia` largura e z0 a z1."""
    r = phi / 2000.0
    return [(eixo - meia + r, z0 + r), (eixo + meia - r, z0 + r), (eixo + meia - r, z1 - r), (eixo - meia + r, z1 - r)]


def _anel_de(linha, phi: float) -> list[tuple[float, float]]:
    us, vs = zip(*linha)
    return _anel((min(us) + max(us)) / 2, (max(us) - min(us)) / 2, min(vs), max(vs), phi)


def _para_dentro(linha, r: float, eixo: float) -> list[tuple[float, float]]:
    """O eixo do estribo da mesa com mísula: cada lado da medida externa `linha` recuado de `r`, com as caudas para o meio da alma."""
    retas = []
    centro = sum(v for _u, v in linha[2:6]) / 4
    for k, ((ua, va), (ub, vb)) in enumerate(zip(linha, linha[1:])):
        n = math.dist((ua, va), (ub, vb))
        nu, nv = -(vb - va) / n, (ub - ua) / n
        meio = (ua + ub) / 2, (va + vb) / 2
        alvo = (eixo, centro) if 0 < k < len(linha) - 2 else (eixo, meio[1])
        if (alvo[0] - meio[0]) * nu + (alvo[1] - meio[1]) * nv < 0.0:
            nu, nv = -nu, -nv
        retas.append(((ua + nu * r, va + nv * r), ((ub - ua) / n, (vb - va) / n)))
    pontos = [retas[0][0]]
    for (p, a), (q, b) in zip(retas, retas[1:]):
        t = ((q[0] - p[0]) * b[1] - (q[1] - p[1]) * b[0]) / (a[0] * b[1] - a[1] * b[0])
        pontos.append((p[0] + t * a[0], p[1] + t * a[1]))
    (p, a), fim = retas[-1], linha[-1]
    t = (fim[0] - p[0]) * a[0] + (fim[1] - p[1]) * a[1]
    return [*pontos, (p[0] + t * a[0], p[1] + t * a[1])]


def _contem(contorno, linha) -> bool:
    """O estribo de eixo `linha` cabe no contorno? O que sobe acima da peça fica na capa, que corre inteira."""
    topo = max(v for _u, v in contorno)
    pontos = [((ua * (4 - k) + ub * k) / 4, (va * (4 - k) + vb * k) / 4) for (ua, va), (ub, vb) in zip(linha, (*linha[1:], linha[0])) for k in range(4)]
    return all(any((q := _largura(contorno, v + dv)) is not None and q[0] - MESMO <= u <= q[1] + MESMO for dv in (-1e-7, 1e-7)) for u, v in pontos if v < topo)


def _deitadas(m: dict) -> list[float]:
    """As alturas dos ramos deitados do estribo da mesa."""
    vs = [v for _u, v in m["linha"]]
    r = m["phi"] / 2000.0
    if not m["misula"]:
        return [min(vs) + r, max(vs) - r]
    return [m["linha"][3][1] + (r if m["linha"][3][1] < m["linha"][0][1] else -r)]


def _altura_livre(z: float, phi: float, outras, sentidos) -> float:
    """A altura mais perto de `z` entre as barras `outras` [(z, meia espessura)]. Sem vão para a nervura, a mais folgada delas; se nela o laço entraria
    mais que `ENCOSTA` em alguma, ele passa por cima (PRE.23s)."""
    def folga(v):
        return min((abs(v - o) - _diametro(phi) / 2 - meia for o, meia in outras), default=1.0)
    perto, longe = ([z + lado * k * PASSO for k in range(int(d / PASSO) + 1) for lado in sentidos] for d in (DESVIO_DO_LACO, SOBE_SOBRE_A_ABA))
    livre = next((v for v in perto if folga(v) >= -MESMO), None)
    if livre is None:
        livre = max(perto, key=folga)
        if folga(livre) < -ENCOSTA:
            livre = next((v for v in longe if folga(v) >= -MESMO), livre)
    return livre


def colocar(d: dict) -> tuple[list, list, set]:
    """(barras, concreto, contatos esperados)."""
    m = _Montagem(d)
    m.planos()
    m.longitudinais()
    m.estribos()
    m.lacos()
    m.encostos()
    if d.get("alca"):                                                   # PRE.23g: um lado para cada uma, para a peça seguir no prumo
        ys = d["alca"]["na_largura"]
        lugares, medidas = [(ys[0], False, 1.0), (ys[1], True, -1.0)], (d["comprimento"], d["alca"]["altura"])
        m.barras = a3.abrir_no_meio(d["alca"], lugares, *medidas, m.barras)
        m.barras = m.com_as_alcas(lugares, medidas)
    for marca, quantidade in d["quantidades"]:
        if m.vezes.get(marca, 0) != quantidade:
            raise ValueError(f"N{marca}: {m.vezes.get(marca, 0)} barras no 3D e {quantidade} na prancha")
    return m.barras, concreto(d), m.contatos
