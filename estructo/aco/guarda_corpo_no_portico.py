"""AS.5e: a força no corrimão na viga de aço em que o guarda-corpo se apoia (D-3724). Sem Qt; kN e m.

Cada montante põe na viga a força horizontal, que a flete de lado, e a torção dela até o centro de torção. As duas vão ao pórtico, como as da escada marinheiro
(`apoio_marinheiro.NoPortico`), e somam-se às combinações, com a força axial. Na viga aberta (I, U, Ue) o bimomento sai da barra resolvida com os vínculos dela
(`torcao_barras.empenamento`); no tubo e nas peças vizinhas, do limite da D-3813."""
from __future__ import annotations

from collections import defaultdict

import numpy as np

from estructo.aco import torcao_barras as tb
from estructo.aco.apoio_marinheiro import NoPortico, barras_do_portico
from estructo.aco.secoes import secao
from estructo.modelo import perfis_metalicos as pf

RETA = 0.9999                            # cosseno entre dois trechos da mesma viga
ABAIXO = 0.05                            # m: o pilar segura a viga quando desce mais que isto do nó


def _no_guarda_corpo(peca) -> bool:
    """No pavimento que se repete, a macro lança o guarda-corpo na primeira repetição (`macros_guarda_corpo._apoios`): nas outras a viga não o tem."""
    return peca.barras[0].origem[0].ocorrencia == 1


class DoCorrimao(NoPortico):
    """O efeito dos guarda-corpos nas peças do pórtico. Falso sem guarda-corpo em viga de aço que possa girar."""

    def __init__(self, edificio, snap, gama: float, juncoes, pecas):
        from estructo.modelo import conjuntos_metalicos as cj
        self._vazio(snap)
        self._juncoes, self._pecas, self._partes, self._feitas = juncoes, pecas, [], {}
        self.quem: dict[str, set[str]] = defaultdict(set)    # elemento → os nomes dos guarda-corpos
        macros = [c for c in edificio.conjuntos_metalicos if c.tipo == cj.GUARDA_CORPO] if pecas else []
        if not macros:
            return
        from estructo.cargas.forca_no_corrimao import montantes
        from estructo.modelo.ligacoes_modelo import dos_perfis
        from estructo.modelo.macros_escada import escadas_retas
        from estructo.modelo.macros_escada_giro import vigas_do_patamar
        self._do_elemento: dict[str, list[int]] = defaultdict(list)
        for k, p in enumerate(pecas):
            if _no_guarda_corpo(p):
                self._do_elemento[p.elemento.id].append(k)
        # a viga em polilinha: a torção de um trecho é flexão do outro, e a conta da barra reta não vale
        rumos = {i: [juncoes.eixos[b.id][0] for k in ks for b in pecas[k].barras] for i, ks in self._do_elemento.items()}
        self._tortas = {i for i, q in rumos.items() if any(abs(float(np.dot(q[0], r))) < RETA for r in q)}
        barras, cortes = {b.id: b for b in edificio.barras_metalicas}, dos_perfis(edificio)
        das_escadas = {i for c in escadas_retas(edificio) for i in c.barras.values()}           # AS.5i
        das_escadas |= {i for c in edificio.conjuntos_metalicos if c.tipo == cj.ESCADA_CENTRAL for i in c.barras.values()}          # AS.11f: as contas estão em `escada_central`
        # AS.11 (D-4342): no patamar da escada a força desce pelos pilaretes, com a marca ou sem ela, e as travessas soldadas seguram o giro da viga
        do_patamar, self._travessas = vigas_do_patamar(edificio)
        no_portico, partes = barras_do_portico(snap), []
        for c in macros:
            v = cj.conferir(cj.GUARDA_CORPO, c.parametros)
            if v["horizontal"] <= 0.0:
                continue
            por_apoio = defaultdict(list)
            for m in montantes(edificio, c, barras, cortes).lista:
                if m.apoio is not None and m.apoio.perfil and m.apoio.id in self._do_elemento and m.apoio.id not in das_escadas and (not v["piso_segura"] or m.apoio.id in do_patamar):
                    por_apoio[m.apoio.id].append(m)
            for ident, lista in por_apoio.items():
                self.quem[ident].add(c.nome)
                self.elementos.add(ident)
                self._partes.append(ident)
                partes.append(self._dos_montantes(ident, lista, gama * v["horizontal"], no_portico[ident]))
        self._juntar(partes)

    def _dos_montantes(self, ident: str, lista, q: float, barras) -> dict[int, np.ndarray]:
        """{ponto: (para fora, para dentro) × (F, M) globais}, com `q` em kN/m de corrimão."""
        saida: dict[int, np.ndarray] = {}
        torques: dict[str, list] = defaultdict(list)
        sinais = np.array([[1.0], [-1.0]])
        for m in lista:
            a, d = m.apoio.a, (m.apoio.b - m.apoio.a) / np.linalg.norm(m.apoio.b - m.apoio.a)
            topo, pe = np.array(m.barra.fim, float), np.array(m.barra.inicio, float)
            eixo = a + float((pe - a) @ d) * d
            f = q * m.leva * np.array([-m.apoio.rumo[1], m.apoio.rumo[0], 0.0])
            i, barra = self._ponto(eixo, barras)
            aqui = next(p + self._pontos[i][1] * (q - p) / np.linalg.norm(q - p) for b, p, q in barras if b == barra)       # junto do apoio, na ponta do trecho que se deforma
            largura = self._juncoes.eixos[barra][1]
            # na viga em pé o centro de torção fica na altura do eixo; na girada, o que ele sobe ou desce soma-se ao braço
            giro = np.cross(topo - eixo, f)
            t = float(giro @ d)
            t += np.copysign(abs(tb.centro_de_torcao(secao(m.apoio.perfil)) * largura[2]) * float(np.linalg.norm(f)), t)
            momento = giro + (t - float(giro @ d)) * d + np.cross(eixo - aqui, f)
            saida[i] = saida.get(i, 0.0) + sinais * np.concatenate([f, momento])
            # o mesmo sentido em toda a peça, qualquer que seja o do trecho
            eixo_x = self._juncoes.eixos[self._pecas[self._do_elemento[ident][0]].barras[0].id][0]
            torques[barra].append((float(eixo @ eixo_x), t * (float(np.sign(d @ eixo_x)) if ident not in self._tortas else 1.0) * sinais[:, 0]))
        self._torques.append(torques)
        return saida

    # --- a viga que o recebe --------------------------------------------------------------------------------------------
    def _tem_conta(self, ident: str) -> bool:
        ks = self._do_elemento[ident]
        s = secao(self._pecas[ks[0]].perfil)
        return ident not in self._tortas and not pf.perfil(s.nome).alturas and s.forma in tb.ABERTAS and tb.tem_conta(s) and len({self._pecas[k].perfil for k in ks}) == 1 and \
            self._pecas[ks[0]].elemento.nome not in self._juncoes.emendadas and bool(self._vinculos(ident)[1])

    def _a_parte(self, n: int, peca) -> bool:
        return self._partes[n] == peca.elemento.id and _no_guarda_corpo(peca) and self._tem_conta(peca.elemento.id)

    def fora_da_soma(self, k: int) -> bool:
        """Se a torção da peça `k`, com o perfil do modelo, está em `direta` e não nas envoltórias."""
        peca = self._pecas[k]
        return peca.elemento.id in self.elementos and _no_guarda_corpo(peca) and self._tem_conta(peca.elemento.id)

    def envoltorias(self, pecas, grupos, linhas, emendadas):
        return super().envoltorias(pecas, grupos, linhas, set(emendadas) | {pecas[self._do_elemento[i][0]].elemento.nome for i in self._tortas & self.elementos})

    def _vinculos(self, ident: str) -> tuple[float, list[tuple[float, str]]]:
        """(abscissa do começo do elemento no rumo dele, [(posição, vínculo ao giro)]). Segura o pilar que desce do nó, ou o apoio; as outras peças, talvez."""
        j, saida = self._juncoes, []
        barras = [b for k in self._do_elemento[ident] for b in self._pecas[k].barras]
        rumo = np.asarray(j.direcao(barras[0]), float)
        nos = {n: float(np.array(j.xyz[n]) @ rumo) for b in barras for n in (b.no_i, b.no_j)}
        comeco = min(nos.values())
        for n, s in nos.items():
            outras = [b for b in j.outras(n, ident) if abs(float(np.dot(j.direcao(b), rumo))) < 0.98]
            desce = any((b.origem[0].motivo == "lance_pilar" or b.origem[0].elemento_id in j.de_pilar) and
                        min(j.xyz[b.no_i][2], j.xyz[b.no_j][2]) < j.xyz[n][2] - ABAIXO for b in outras)
            if desce or j.raiz(n) in j.apoiados or any(b.origem[0].elemento_id in self._travessas for b in outras):
                saida.append((s - comeco, tb.PRESO))
            elif outras:
                saida.append((s - comeco, tb.TALVEZ))
        return comeco, sorted(saida)

    def direta(self, k: int, peca, x: np.ndarray):
        """(bimomento, T livre, T do empenamento) em cada estação da peça `k`, a soma dos guarda-corpos dela; None sem eles. `peca`: com o perfil que se verifica."""
        ident = peca.elemento.id
        if ident not in self.elementos or not _no_guarda_corpo(peca) or not self._tem_conta(ident):
            return None
        s = secao(peca.perfil)
        if s.forma not in tb.ABERTAS or not tb.tem_conta(s):
            return None
        if (k, peca.perfil) not in self._feitas:
            ks = self._do_elemento[ident]
            comeco, nos = self._vinculos(ident)
            primeira = self._pecas[k].barras[0]
            rumo = np.asarray(self._juncoes.direcao(self._pecas[ks[0]].barras[0]), float)
            de, ate = (float(np.array(self._juncoes.xyz[n]) @ rumo) - comeco for n in (primeira.no_i, primeira.no_j))
            comprimento = sum(self._pecas[q].L for q in ks)
            total, tudo = 0.0, 0.0
            for n, dela in enumerate(self._torques):
                if self._partes[n] == ident:
                    aplicados = [(p - comeco, float(t[0])) for lista in dela.values() for p, t in lista]
                    tudo += sum(abs(t) for _p, t in aplicados)
                    total = total + np.array(tb.empenamento(s, comprimento, aplicados, nos, de + x if ate > de else de - x))
            self._feitas[k, peca.perfil] = tuple(total)
            nome = peca.elemento.nome
            self.nas_pontas[nome] = max(self.nas_pontas.get(nome, 0.0), min(float((total[1] + total[2]).max()), tudo))
        return self._feitas[k, peca.perfil]
