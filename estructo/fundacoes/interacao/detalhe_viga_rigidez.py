"""SE.3f2b: as barras e os estribos da viga de rigidez da sapata, para a prancha. Sem Qt.

Barras corridas de ponta a ponta nas duas faces, com gancho a 90° nas pontas, e estribos em zonas: a armadura necessária (`vigas_rigidez`) é refeita com a
altura útil das barras escolhidas, que ficam por cima da malha da sapata e, no cruzamento, por dentro das da outra direção (D-2884). NBR 6118:2023: flexão
17.2 e 17.3.5; pele 17.3.5.2.3; cortante 17.4.2.2; espaçamentos 18.3.2.2 e 18.3.3.2; ancoragem com gancho na ponta 9.4.2.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from estructo.concreto import ancoragem as anc
from estructo.desenho.ferros import filtrar
from estructo.vigas import cortante, detalhamento, flexao, torcao

BITOLAS = (10.0, 12.5, 16.0, 20.0, 25.0)
BITOLAS_ESTRIBO = (6.3, 8.0, 10.0, 12.5)
BITOLAS_PELE = (8.0, 10.0, 12.5)
AGREGADO = 19.0                           # mm, brita 1
CAMADAS = 2
S_MIN = 7.0                               # cm, passagem do vibrador, como na calculadora de vigas: abaixo disso, estribo mais grosso ou com mais ramos
VAO_ENTRE_ZONAS = 0.80                    # m: duas zonas de estribos mais próximas que isso, com o pilar no meio, são uma só
GANHO_DA_ZONA = 2.5                       # cm: com menos que isso entre os dois espaçamentos, um só na viga inteira
FOLGA_DE_AREA = 1.10                      # entre arranjos com áreas até 10 % acima da menor, o de menos barras


@dataclass(frozen=True)
class _Materiais:
    fck: float                            # MPa
    fyk: float


@dataclass(frozen=True)
class Face:
    arranjo: detalhamento.Arranjo         # `prof` da face do concreto, com o cobrimento lateral
    recuo: float                          # cm a mais até as barras, a malha da sapata ou as barras da outra viga
    pedida: float                         # cm², com a altura útil deste arranjo
    ancorada: bool

    @property
    def d_linha(self) -> float:
        """cm, da face ao centro das barras."""
        return self.arranjo.prof_cg + self.recuo


@dataclass(frozen=True)
class Zona:
    x0: float                             # m, o primeiro e o último estribo
    x1: float
    n: int
    s: float                              # cm


@dataclass(frozen=True)
class Detalhe:
    nome: str
    b: float                              # m
    h: float
    comprimento: float
    cobrimento: float
    fck: float
    inferior: Face
    superior: Face
    pele: detalhamento.Pele | None
    phi_estribo: float                    # mm
    ramos: int
    zonas: tuple[Zona, ...]
    asw: float                            # cm²/m pedida na zona mais carregada
    com_esforcos: bool

    @property
    def estribos(self) -> int:
        return sum(z.n for z in self.zonas)


def _pedida(b: float, h: float, d_linha: float, comprimida: float, fck: float, fyk: float, m: float) -> tuple[float, float]:
    """(As, As′) em cm², com a mínima; `d_linha` e `comprimida`: das duas faces, em m. ValueError quando a seção não resiste."""
    r = flexao.dimensionar_md(b, h, d_linha, fck, max(abs(m), 1e-3), fyk, d_linha_comp=comprimida)
    if not (np.isfinite(r.as_adotada) and r.ok):
        raise ValueError("a seção não resiste ao momento")
    return float(r.as_adotada), float(r.as_comp)


def _arranjo(area_de, phi: float, b: float, c: float, recuo: float, phi_t: float, n: int = 2) -> tuple[detalhamento.Arranjo, float]:
    """O arranjo de `n` ou mais barras `phi` cuja área cobre a que a altura útil dele pede (`area_de(d′ em m)`)."""
    for _ in range(60):
        a = detalhamento.arranjar(n, phi, 100.0 * b, 100.0 * c, phi_t, AGREGADO)
        if a.camadas > CAMADAS:
            break
        area = area_de((a.prof_cg + recuo) / 100.0)
        if a.area >= area - 1e-9:
            return a, area
        n = max(n + 1, detalhamento.barras_para_area(area, phi))
    raise ValueError(f"as barras não cabem em {CAMADAS} camadas")


def alfa_do_gancho(phi: float, phi_t: float, c: float) -> float:
    """0,7 com o cobrimento no plano normal ao do gancho, c + φt, de ao menos 3φ; senão, 1 (9.4.2.5). `c` em m, bitolas em mm."""
    return 0.7 if 1000.0 * c + phi_t >= 3.0 * phi - 1e-9 else 1.0


def _ancorada(arranjo, phi_t: float, pedida: float, s, m, h: float, a_l: float, c: float, comprimento: float, fck: float, fyk: float, boa: bool) -> bool:
    """Se, da ponta com gancho para dentro, a barra ancora a força do momento deslocado de `a_l` (17.4.2.2 c). Conta a partir de h/2
    da ponta, o x mínimo do Eurocode 2 para a base de fundação (EN 1992-1-1, 9.8.2.2); a NBR 6118 não dá esse limite."""
    maior = float(np.max(m))
    if maior <= 0.0:
        return True
    lb = alfa_do_gancho(arranjo.phi, phi_t, c) * anc.lb(fck, arranjo.phi, f"CA-{fyk / 10.0:.0f}", boa_aderencia=boa) / 1000.0
    x = np.linspace(c, comprimento - c, max(2, math.ceil((comprimento - 2.0 * c) / 0.01) + 1))                       # de 1 em 1 cm
    vizinhos = np.clip(x[:, None] + np.linspace(-a_l, a_l, 9), 0.0, comprimento)
    ponta = np.minimum(x, comprimento - x)
    disponivel = arranjo.area * np.minimum(1.0, (ponta - c + 1e-9) / lb)
    falta = disponivel < pedida * np.interp(vizinhos, s, m).max(axis=1) / maior - 1e-6
    return not bool(np.any(falta & (ponta >= h / 2.0 - 1e-9)))


def _face(area_de, momentos, a_l: float, bitolas, b: float, c: float, recuo: float, phi_t: float, viga, dados, boa: bool, altura: float,
          minimo: int) -> Face:
    """`altura`: cm livres para a perna do gancho; `minimo`: uma barra em cada ramo dos estribos."""
    s = viga.s
    opcoes = []
    for phi in bitolas:
        n = minimo if (_perna(phi) or altura) <= altura else 0                  # o gancho de norma tem de caber na altura
        while n:
            try:
                a, area = _arranjo(area_de, phi, b, c, recuo, phi_t, n)
            except (detalhamento.ErroDetalhamento, ValueError):
                break
            opcoes.append(Face(a, recuo, area, _ancorada(a, phi_t, area, s, momentos, viga.h, a_l, c, viga.comprimento, dados.fck, dados.fyk, boa)))
            n = 0 if opcoes[-1].ancorada else a.n + 1                          # mais barras dividem a força que cada uma ancora
    if not opcoes:
        raise ValueError("nenhum arranjo de barras cabe na viga")
    opcoes = [o for o in opcoes if o.ancorada] or opcoes
    menor = min(o.arranjo.area for o in opcoes)
    return min((o for o in opcoes if o.arranjo.area <= FOLGA_DE_AREA * menor), key=lambda o: (o.arranjo.n, o.arranjo.area))


def _perna(phi: float) -> float | None:
    """cm, a perna mínima do gancho a 90° (9.4.2.3)."""
    from estructo.fundacoes.sapatas.sapatacalc import rules
    perna = rules.perna_minima_gancho(phi, 500.0)
    return None if perna is None else 100.0 * perna


def _decalagem(viga, d: float, dados) -> float:
    """m, o aℓ do modelo I."""
    return cortante.dimensionar(100.0 * viga.b, 100.0 * d, flexao.concreto(dados.fck), viga.v, fywk=dados.fyk).a_l / 100.0


def _estribos(viga, d: float, dados, c: float, bitolas):
    """(ø, ramos, `torcao.Estribos` do maior cortante, função do espaçamento em cm pelo cortante)."""
    conc, achados = flexao.concreto(dados.fck), []
    for ramos in (2, 4):
        for phi in bitolas:
            def pelo(v, phi=phi, ramos=ramos):
                return torcao.estribos(cortante.dimensionar(100.0 * viga.b, 100.0 * d, conc, v, fywk=dados.fyk), None, phi, ramos, 100.0 * c)
            try:
                e = pelo(viga.v)
            except cortante.ErroEntrada:
                continue
            if e.phi <= e.phi_max + 1e-9 and e.st <= e.st_max + 1e-9:
                achados.append((phi, ramos, e, pelo))
                if e.s >= S_MIN:
                    return achados[-1]
    if not achados:
        raise ValueError("nenhum estribo atende")
    return max(achados, key=lambda a: a[2].s)


def _zonas(viga, pelo, x0: float, x1: float) -> tuple[Zona, ...]:
    """As zonas de estribos entre `x0` e `x1` (m): os trechos que pedem mais que a armadura mínima com o espaçamento do maior cortante."""
    apertado, folgado = pelo(viga.v).s, pelo(0.0).s

    def nominal(s):                                                            # de 1 em 1 cm; abaixo de 10, de 0,5 em 0,5
        return math.floor(s + 1e-9) if s >= 10.0 else s
    apertado, folgado = nominal(apertado), nominal(folgado)
    trechos = []
    if folgado - apertado >= GANHO_DA_ZONA and len(viga.s):
        v = np.maximum(np.abs(viga.v_min), np.abs(viga.v_max))
        for a, b, q in zip(viga.s[::2], viga.s[1::2], np.maximum(v[::2], v[1::2])):
            if nominal(pelo(float(q)).s) < folgado:
                a, b = max(float(a), x0), min(float(b), x1)
                if trechos and a - trechos[-1][1] < VAO_ENTRE_ZONAS:
                    trechos[-1][1] = b
                else:
                    trechos.append([a, b])
        if trechos and trechos[0][0] - x0 < VAO_ENTRE_ZONAS:
            trechos[0][0] = x0
        if trechos and x1 - trechos[-1][1] < VAO_ENTRE_ZONAS:
            trechos[-1][1] = x1
    else:
        trechos, folgado = [[x0, x1]], apertado
    limites, x = [], x0
    for a, b in trechos:
        limites += [(x, a, folgado)] if a > x + 1e-6 else []
        limites.append((a, b, apertado))
        x = b
    limites += [(x, x1, folgado)] if x1 > x + 1e-6 else []
    saida = []
    for k, (a, b, s) in enumerate(limites):
        n = max(1, math.ceil(100.0 * (b - a) / s - 1e-9))
        passo = (b - a) / n
        saida.append(Zona(a, b, n + 1, s) if k == 0 else Zona(a + passo, b, n, s))
    return tuple(saida)


def detalhar(viga, fck: float, fyk: float, cobrimento: float, malha: float, *, acima: float = 0.0, abaixo: float = 0.0, bitolas=None) -> Detalhe:
    """`viga`: `vigas_rigidez.VigaDeRigidez`, ou a de `sem_esforcos`; `malha`: espessura (cm) da malha inferior da sapata, debaixo da viga; `acima` e
    `abaixo`: o que as barras da viga da outra direção ocupam (cm) embaixo e em cima; `bitolas`: as do escritório. ValueError quando a seção não serve."""
    c, b, h = float(cobrimento), viga.b, viga.h
    longas, finas = filtrar(BITOLAS, bitolas), filtrar(BITOLAS_ESTRIBO, bitolas)
    dados = _Materiais(fck, fyk)
    phi_t, ramos, recuos = finas[0], 2, (malha + acima, abaixo)
    m_inf, m_sup = max(viga.inferior.valor, 0.0), max(-viga.superior.valor, 0.0)
    env = (np.maximum(viga.m_max, 0.0), np.maximum(-viga.m_min, 0.0))
    altura = 100.0 * (h - 2.0 * c) - sum(recuos)

    def area(m, outra, da_outra):
        """As da face com o momento dela e a que ela dá, comprimida, ao momento da `outra`, com o d′ (m) das barras escolhidas lá."""
        def de(d_linha):
            propria = _pedida(b, h, d_linha, da_outra, fck, fyk, m)[0] if m > 0.0 or not viga.tem_esforco else 0.0
            return max(propria, _pedida(b, h, da_outra, d_linha, fck, fyk, outra)[1] if outra > 0.0 else 0.0)
        return de

    def faces():
        """As duas faces, cada uma com o d′ da outra, até as barras não mudarem; o d′ só cresce, para terminar."""
        d_linha = [c + phi_t / 1000.0 + 0.01 + r / 100.0 for r in recuos]        # barra de 20 mm
        while True:
            a_l = _decalagem(viga, h - max(d_linha), dados)
            feitas = (_face(area(m_inf, m_sup, d_linha[1]), env[0], a_l, longas, b, c, recuos[0], phi_t, viga, dados, True, altura, ramos),
                      _face(area(m_sup, m_inf, d_linha[0]), env[1], a_l, longas, b, c, recuos[1], phi_t, viga, dados, h <= 0.30, altura, ramos))
            novos = [max(x, f.d_linha / 100.0) for x, f in zip(d_linha, feitas)]
            if max(novos[0] - d_linha[0], novos[1] - d_linha[1]) < 1e-9:
                return feitas
            d_linha = novos
    for _ in range(2 * len(finas) + 2):
        inferior, superior = faces()
        d = h - max(inferior.d_linha, superior.d_linha) / 100.0
        novo, novos_ramos, estribo, pelo = _estribos(viga, d, dados, c, finas)
        if novo <= phi_t and novos_ramos <= ramos:
            break
        phi_t, ramos = max(novo, phi_t), max(ramos, novos_ramos)
    r = cortante.dimensionar(100.0 * b, 100.0 * d, flexao.concreto(fck), viga.v, fywk=fyk)
    if not r.bielas_ok:
        raise ValueError("a biela comprimida não resiste ao cortante")
    area_pele, pele = detalhamento.armadura_pele(100.0 * b, 100.0 * h), None
    if area_pele is not None:
        pele = detalhamento.armar_pele(area_pele, filtrar(BITOLAS_PELE, bitolas)[0], 100.0 * b, 100.0 * c, phi_t,
                                       max(x.prof for x in superior.arranjo.barras) + superior.recuo,
                                       100.0 * h - max(x.prof for x in inferior.arranjo.barras) - inferior.recuo)
    dentro = _primeiro_estribo(c, max(superior.arranjo.phi, inferior.arranjo.phi), phi_t)
    return Detalhe(viga.nome, b, h, viga.comprimento, c, fck, inferior, superior, pele, phi_t, ramos, _zonas(viga, pelo, dentro, viga.comprimento - dentro),
                   100.0 * r.asw, viga.tem_esforco)


def _primeiro_estribo(c: float, phi: float, phi_t: float) -> float:
    """m, da ponta da viga: fora da dobra dos ganchos das barras (D da Tabela 9.2), de 0,5 em 0,5 cm."""
    from estructo.desenho.barra import pino_minimo
    pino = pino_minimo(phi, "50A", "longitudinal") or 5.0 * phi
    return math.ceil((100.0 * c + phi / 10.0 + pino / 20.0 + 1.15 * phi_t / 20.0) * 2.0 - 1e-9) / 200.0


def sem_esforcos(nome: str, b: float, h: float, comprimento: float):
    """A viga fora do modelo conjunto ou na sapata rígida: armadura mínima nas duas faces, porque a sapata é dimensionada sem ela (D-2883)."""
    from estructo.fundacoes.interacao.vigas_rigidez import MomentoDaViga, VigaDeRigidez
    zero, s = MomentoDaViga(0.0, 0.0, "", 0.0, 0.0), np.array([0.0, comprimento])
    nada = np.zeros(2)
    return VigaDeRigidez(nome, b, h, comprimento, h, zero, zero, 0.0, "", 0.0, 0.0, s, nada, nada, nada, nada, ())


__all__ = ["Detalhe", "Face", "Zona", "detalhar", "sem_esforcos"]
