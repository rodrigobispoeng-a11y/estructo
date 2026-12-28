"""A chapa simples das pontas do requadro do piso (AS.6c, D-3740), com os esforços do pórtico na ponta de cada barra. Sem Qt.

A barra é rotulada no eixo do apoio. A força cortante vai da coluna de parafusos à alma do apoio, e o momento V·e dessa distância conta dos dois
lados: no grupo de parafusos, pela distribuição elástica, e na chapa com a solda. É mais do que os dois recebem juntos, e fica do lado da segurança.
Cada resistência é a de `aco.ligacoes`; as medidas são as das peças que estão no modelo.
"""
from __future__ import annotations

import math

import numpy as np

from estructo.aco import ligacoes as lg
from estructo.aco.barra_carregada import Verificacao
from estructo.aco.barras import Passo
from estructo.aco.fabricacao import PARAFUSOS
from estructo.aco.materiais import GAMA_A1, GAMA_A2
from estructo.aco.materiais import aco as buscar_aco
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo.perfis_metalicos import catalogo, perfil

LIGACAO = "Ligação do requadro"
FURO_A_MAIS = 2.0                # mm somados ao furo na área líquida (NBR 8800:2024, 5.2.4.1)
FOLGA = 10.0                     # mm da ponta da barra ao apoio, quando ela não tem recorte
NAS_COSTAS = 0.10                # m entre as origens das duas chapas
DE_LADO = 0.10                   # da maior cortante: além disso, a força fora do plano da alma vira aviso


class Ponta:
    """As medidas de uma ligação, em mm, com x da alma do apoio para a barra e z para cima, a partir do eixo dela."""

    def __init__(self, nome_do_perfil: str, aco_da_barra, chapa, parafusos, solda, recortes, alma_do_apoio: float, aco_do_apoio, comprimento: float, dos_dois_lados: bool = False) -> None:
        p, O, u, v = perfil(nome_do_perfil), np.array(chapa.origem), np.array(chapa.u), np.array(chapa.v)
        local = lambda q: (1000 * float((np.array(q) - O) @ u), 1000 * float((np.array(q) - O) @ v))
        xs, zs = zip(*((1000 * x, 1000 * z) for x, z in chapa.contorno))
        self.t, self.altura, self.largura, self.meio = chapa.espessura, max(zs) - min(zs), max(xs) - min(xs), (max(zs) + min(zs)) / 2
        self.d, self.furo = PARAFUSOS[parafusos.diametro][:2]
        self.classe, self.lugares = lg.classe(parafusos.classe), sorted(local(q) for q in parafusos.lugares)
        self.aco, self.aco_da_barra, self.tw = buscar_aco(chapa.aco), aco_da_barra, p.tw
        self.alma_do_apoio, self.aco_do_apoio = alma_do_apoio, aco_do_apoio
        self.dos_dois_lados = dos_dois_lados                         # outra chapa do requadro nas costas da mesma alma
        self.perna = solda.perna or lg.perna_minima(min(chapa.espessura, alma_do_apoio))
        self.fw, self.lados = lg.fw_do_eletrodo(solda.eletrodo), 2
        self.cima, self.baixo, self.recorte, self.recuo = p.h / 2, -p.h / 2, 0.0, FOLGA
        for a, b, v0, v1, *_raio in recortes:
            (xa, _), (xb, _) = local(a), local(b)
            if min(xa, xb) > 500 * comprimento:                      # o da outra ponta da barra
                continue
            self.recuo, self.recorte = min(xa, xb), max(xa, xb)
            if v1 > 0:
                self.cima = min(self.cima, 1000 * v0)
            else:
                self.baixo = max(self.baixo, 1000 * v1)
        self.recortada = self.cima < p.h / 2 - 0.5, self.baixo > -p.h / 2 + 0.5
        self.x = sum(x for x, _z in self.lugares) / len(self.lugares)
        self.z = sum(z for _x, z in self.lugares) / len(self.lugares)

    def _livre(self, esquerda: float, direita: float, baixo: float, cima: float) -> float:
        """mm de aço entre um furo e a borda ou o furo vizinho mais próximo, em qualquer direção."""
        bordas = [min(x - esquerda, direita - x, z - baixo, cima - z) - self.furo / 2 for x, z in self.lugares]
        entre = [math.dist(p, q) - self.furo for k, p in enumerate(self.lugares) for q in self.lugares[k + 1:]]
        return min((*bordas, *entre))

    def conferir(self, V: float, N: float) -> list[lg.Conferencia]:
        """V e N em kN."""
        c, n, e = [], len(self.lugares), self.x
        M = V * e                                                    # kN·mm
        passos = (Passo("V", V, "kN"), Passo("N", N, "kN"), Passo("e", e, "mm"))
        r2 = sum((x - self.x) ** 2 + (z - self.z) ** 2 for x, z in self.lugares)
        fb = max(math.hypot(N / n + (M * abs(z - self.z) / r2 if r2 else 0.0), V / n + (M * abs(x - self.x) / r2 if r2 else 0.0)) for x, z in self.lugares)

        def por(titulo: str, x: lg.Conferencia) -> None:
            c.append(lg.Conferencia(titulo, x.item, x.sd, x.rd, x.unidade, passos=(*passos, *x.passos)))

        def simples(titulo: str, item: str, sd: float, rd: float, unidade: str, *mais) -> None:
            c.append(lg.Conferencia(titulo, item, sd, rd, unidade, passos=(*passos, *mais)))
        por("Corte no parafuso", lg.corte(fb, self.d, self.classe))
        z0, z1 = self.meio - self.altura / 2, self.meio + self.altura / 2
        por("Contato na chapa", lg.contato(fb, self._livre(0.0, self.largura, z0, z1), self.d, self.t, self.aco.fu))
        por("Contato na alma", lg.contato(fb, self._livre(self.recuo, math.inf, self.baixo, self.cima), self.d, self.tw, self.aco_da_barra.fu))
        f, alto, fundo = math.hypot(V, N), max(z for _x, z in self.lugares), min(z for _x, z in self.lugares)
        linhas, cheio = len({round(z) for _x, z in self.lugares}), self.furo + FURO_A_MAIS
        coluna = max(x for x, _z in self.lugares)

        def bloco(titulo: str, corre: float, tracao: float, t: float, a) -> None:
            agv, colunas = corre * t, len(self.lugares) / linhas
            por(titulo, lg.rasgamento_em_bloco(f, agv, agv - (linhas - 0.5) * cheio * t, (tracao - (colunas - 0.5) * cheio) * t, a.fy, a.fu,
                                               1.0 if colunas <= 1 else 0.5))
        x0 = min(x for x, _z in self.lugares)
        bloco("Rasgamento em bloco da chapa", min(z1 - fundo, alto - z0), self.largura - x0, self.t, self.aco)
        corridas = [s for s, sim in ((self.cima - fundo, self.recortada[0]), (alto - self.baixo, self.recortada[1])) if sim]
        if corridas:                                                 # com a mesa inteira o bloco não sai
            bloco("Rasgamento em bloco da alma", min(corridas), coluna - self.recuo, self.tw, self.aco_da_barra)
        for onde, h, t, a in (("chapa", self.altura, self.t, self.aco), ("alma", self.cima - self.baixo, self.tw, self.aco_da_barra)):
            simples(f"Cortante na {onde}", "6.5.5", V, min(0.6 * a.fy * h * t / GAMA_A1, 0.6 * a.fu * (h - linhas * cheio) * t / GAMA_A2) / 1e3, "kN",
                    Passo("h", h, "mm"), Passo("t", t, "mm"), Passo("furos na seção", linhas))
        rd = self.t * self.altura ** 2 / 6 * self.aco.fy / GAMA_A1 / 1e6
        md = M / 1e3 + rd * N / (self.altura * self.t * self.aco.fy / GAMA_A1 / 1e3)          # a normal entra pela parcela dela
        simples("Flexão da chapa", "5.4.2", md, rd, "kN·m", Passo("h", self.altura, "mm"), Passo("t", self.t, "mm"))
        if any(self.recortada):
            h = self.cima - self.baixo                               # a mesa que ficou não conta
            simples("Flexão da alma no recorte", "5.4.2", V * self.recorte / 1e3, self.tw * h ** 2 / 6 * self.aco_da_barra.fy / GAMA_A1 / 1e6, "kN·m",
                    Passo("fim do recorte", self.recorte, "mm"), Passo("h", h, "mm"), Passo("t", self.tw, "mm"))
        por_mm = math.hypot(V / (self.lados * self.altura), N / (self.lados * self.altura) + M / (self.lados * self.altura ** 2 / 6))
        s = lg.filete(1000 * por_mm, 1000.0, self.perna * math.sqrt(0.5), 0.0, self.fw)
        c.append(lg.Conferencia("Solda da chapa", s.item, s.sd, s.rd, "kN/m", passos=(*passos, Passo("perna", self.perna, "mm"), *s.passos)))
        alma = self.alma_do_apoio / (2 if self.dos_dois_lados else 1)              # cada lado com a metade
        simples("Alma do apoio junto da solda", "6.5.5", 1000 * por_mm, 0.6 * self.aco_do_apoio.fu * alma / GAMA_A2, "kN/m",
                Passo("t", alma, "mm"), Passo("fu", self.aco_do_apoio.fu, "MPa"))
        return c


def _na_frente(pares) -> list[int]:
    """Os índices dos (V, N) que nenhum outro cobre: toda conferência cresce com os dois."""
    saida, maior = [], -1.0
    for k in sorted(range(len(pares)), key=lambda k: (-pares[k][0], -pares[k][1])):
        if pares[k][1] > maior + 1e-9:
            saida.append(k)
            maior = pares[k][1]
    return saida


def verificar(verificador, aco_do_perfil) -> tuple[list, list[str]]:
    """(`PerfilVerificado` da pior ligação do requadro de cada piso, avisos)."""
    from estructo.aco.verificacao_edificio import PerfilVerificado
    e = verificador.edificio
    macros = [c for c in e.conjuntos_metalicos if c.tipo == cj.PISO]
    barras = {b.id: b for b in e.barras_metalicas}
    if not any(barras[i].funcao == bm.REQUADRO for c in macros for i in c.barras.values() if i in barras):
        return [], []
    por_id = {o.id: o for campo in ("chapas_metalicas", "parafusos_metalicos", "soldas_metalicas") for o in getattr(e, campo)}
    perfis = {**{b.id: b.perfil for b in e.barras_metalicas}, **{v.id: v.perfil for p in e.pavimentos for v in p.vigas}}
    pecas = {p.elemento.id: k for k, p in enumerate(verificador.pecas)}
    saida, avisos = [], []
    chapas: dict[str, list] = {}                                     # apoio → chapas do requadro soldadas nele, de todos os pisos
    for c in macros:
        for k, i in c.criadas.items():
            if k.startswith("A") and k.endswith("S") and i in por_id:
                chapas.setdefault(por_id[i].principal, []).extend(por_id[j] for j in por_id[i].secundarias if j in por_id)
    for c in macros:
        pior: tuple | None = None
        sem, de_lado = [], []
        for chave, i in c.barras.items():
            b = barras.get(i)
            if b is None or b.funcao != bm.REQUADRO or i not in pecas or b.perfil not in catalogo():
                continue
            esf = verificador._esforcos(pecas[i])  # noqa: SLF001
            nomes = verificador._nomes_da(pecas[i])  # noqa: SLF001
            for ponta, letra in enumerate("if"):
                nome = f"{chave}{letra}"
                chapa, grupo, solda = (por_id.get(c.criadas.get(f"{nome}{x}")) for x in ("CH", "PF", "S"))
                if f"{nome}CB" in c.criadas:                         # chumbada no concreto: a macro já avisa
                    continue
                apoio = perfis.get(solda.principal) if solda else None
                if chapa is None or grupo is None or not grupo.lugares or apoio not in catalogo():
                    sem.append(nome)
                    continue
                recortes = [r[1:] for r in c.recortes if r[0] == i]
                p = Ponta(b.perfil, aco_do_perfil(b.perfil), chapa, grupo, solda, recortes, perfil(apoio).tw, aco_do_perfil(apoio), b.comprimento,
                          any(x is not chapa and math.dist(x.origem, chapa.origem) < NAS_COSTAS for x in chapas[solda.principal]))
                na_ponta = esf[:, -1 if ponta else 0]
                pares = [(abs(float(x[2])), abs(float(x[0]))) for x in na_ponta]
                lateral, V = float(np.abs(na_ponta[:, 1]).max()), max(v for v, _n in pares)
                if lateral > max(0.5, DE_LADO * V):
                    de_lado.append(nome)
                for k in _na_frente(pares):
                    casos = [Verificacao(x.titulo, x.sd, x.rd, x.unidade, x.aproveitamento, nomes[k], "", None, x.item, x.passos) for x in p.conferir(*pares[k])]
                    maior = max(x.aproveitamento for x in casos)
                    if pior is None or maior > pior[0]:
                        pior = (maior, nome, chapa, casos, len(grupo.lugares), grupo.diametro)
        if pior is not None:
            _m, nome, chapa, casos, n, d = pior
            saida.append(PerfilVerificado(chapa.id, f"{c.nome}-{nome}", LIGACAO, f"Chapa {chapa.descricao} com {n} {d}", chapa.aco, 0.0, (0.0, 0.0), 0.0, (),
                                          verificacoes=tuple(sorted(casos, key=lambda x: -x.aproveitamento))))
        if sem:
            avisos.append(f"{c.nome}: ligação do requadro sem verificar em {', '.join(sem)}, por falta da chapa, dos parafusos ou da solda.")
        if de_lado:
            avisos.append(f"{c.nome}: a chapa do requadro em {', '.join(de_lado)} recebe força fora do plano da alma, que não foi verificada.")
    return saida, avisos
