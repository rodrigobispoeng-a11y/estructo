"""O recorte livre na ponta do perfil (MET.42, pedido do Eng. Rodrigo de 27/12/2026: «ferramentas de recorte de perfis», como no Advance Steel). Sem Qt.

É uma macro de uma peça só, que não depende de outra: encurta ou estica a ponta, inclina o corte e tira um dente das mesas. Mede-se de onde a ponta está
hoje, contando o corte que outra ligação já fez nela. A linha lançada não muda, e o pórtico continua o mesmo.
"""
from __future__ import annotations

import math

import numpy as np

from estructo.geometria import canto_do_recorte as cr
from estructo.geometria import ligacoes_metalicas as gl
from estructo.modelo import ligacoes_modelo as lm
from estructo.modelo import pecas_soldadas as ps
from estructo.modelo import perfis_metalicos as pf
from estructo.modelo.ligacoes_modelo import LigacaoInvalida

COM_RECORTE = ("I", "U", "Ue")
ALEM = 0.01                      # m do corte para fora da ponta
SOBRA_NA_ALMA = 20.0             # mm que os dois recortes deixam da altura
QUAIS = {lm.NO_INICIO: (0,), lm.NO_FIM: (1,), lm.NAS_DUAS_PONTAS: (0, 1)}
MINIMO = 5.0                     # mm de recorte na borda mais curta da ponta inclinada


def recortar(obra, v: dict, f) -> None:
    ident = obra.x.pecas[0]
    if obra.tipo(ident) == ps.PILAR:
        raise LigacaoInvalida(f"{obra.nome(ident)} é um pilar, e o recorte é da viga ou da barra que chega nele (D-3460)")
    if v["recuo"] < 0 and obra.tipo(ident) == ps.VIGA:
        raise LigacaoInvalida(f"{obra.nome(ident)} é uma viga do pavimento e não passa da linha dela: estique a linha com «Ajustar ponta»")
    quais = QUAIS[v["ponta"]]
    ja = next((x for x in obra.e.ligacoes_metalicas if x.tipo == lm.NA_PONTA and x.id != obra.x.id and x.pecas == [ident]
               and set(QUAIS[x.parametros["ponta"]]).intersection(quais)), None)
    if ja is not None:
        raise LigacaoInvalida(f"{ja.nome} já recorta esta ponta de {obra.nome(ident)}: mude os valores dele")
    for pontas in das_linhas(obra, ident):
        onde = [_uma(obra, ident, v, f, *pontas[k]) for k in quais]
        if len(quais) == 2 and math.dist(*onde) < 2 * gl.TOCO:
            raise LigacaoInvalida(f"os dois cortes tiram quase toda a peça {obra.nome(ident)}")
    if not f.cortes and not f.recortes:
        raise LigacaoInvalida("diga quanto encurtar, a inclinação ou a altura do recorte")


def das_linhas(obra, ident: str) -> list[list[tuple]]:
    """Por repetição do pavimento, [(prisma, ponta, para fora)] do início e do fim da peça."""
    saida = []
    for trechos, _inicio, _eixo in gl._linhas(obra, ident):  # noqa: SLF001
        q, r = trechos[0], max(trechos, key=lambda t: float((t.origem + t.s1 * t.R[:, 0]) @ t.R[:, 0]))
        saida.append([(q, *gl._pontas(q)[0]), (r, *gl._pontas(r)[1])])  # noqa: SLF001
    return saida


def quem_corta(edificio, ident: str, ponta, fora, fora_do_id: str = "", as_do_tipo: bool = False):
    """(ligação, onde ela deixa a ponta, normal do corte) da que mais corta esta ponta; None sem nenhuma. `as_do_tipo`: contando os recortes na ponta."""
    achadas = []
    for x in edificio.ligacoes_metalicas:
        if x.id == fora_do_id or x.tipo == lm.NA_PONTA and not as_do_tipo:
            continue
        for i, a, b, n in x.cortes:
            de, ate = (float((np.array(p) - ponta) @ fora) for p in (a, b))
            if i == ident and ate > de and ate > -0.02 and float(np.linalg.norm(np.array(a) - ponta - de * fora)) < 0.05:
                n = np.array(n, float)
                achadas.append((de, x, n if n @ fora > 0 else -n))
    if not achadas:
        return None
    de, x, n = min(achadas, key=lambda t: t[0])
    return x, ponta + de * fora, n


def _uma(obra, ident: str, v: dict, f, q, ponta, fora) -> np.ndarray:
    """Corta e recorta uma ponta; devolve onde o corte passa no eixo."""
    p, largura, altura = pf.perfil(q.nome), q.R[:, 1], q.R[:, 2]
    outra = quem_corta(obra.e, ident, ponta, fora, obra.x.id)
    if outra is not None and v["recuo"] < 0:
        raise LigacaoInvalida(f"a ponta de {obra.nome(ident)} já é cortada por {outra[0].nome}: mude a folga lá")
    onde = (ponta if outra is None else outra[1]) - v["recuo"] / 1000.0 * fora
    if float((onde - ponta) @ fora) + q.s1 - q.s0 < gl.TOCO:
        raise LigacaoInvalida(f"o corte tira quase toda a peça {obra.nome(ident)}")
    na_altura, na_largura = math.tan(v["inclina_altura"]), math.tan(v["inclina_largura"])
    n = fora - na_altura * altura - na_largura * largura     # o plano: quanto a ponta avança em cada lugar da seção
    n = n / float(np.linalg.norm(n))
    if float(n @ fora) < lm.COSSENO_DO_CORTE + 0.01:
        raise LigacaoInvalida("a ponta está inclinada demais nas duas direções")
    reto = abs(na_altura) + abs(na_largura) < 1e-9
    if not v["recuo"] and reto:                              # a ponta fica como está, e pode já ser inclinada
        de_antes = outra[2] if outra is not None else q.n0 if fora @ q.R[:, 0] < 0 else q.n1
        if de_antes is not None:
            n = np.array(de_antes, float) if outra is not None else q.R @ np.array(de_antes, float)          # a do prisma vem nos eixos dele
            n = n / float(n @ fora)
            na_altura, na_largura = -float(n @ altura), -float(n @ largura)
    else:
        f.cortar(ident, onde, onde + max(float((ponta - onde) @ fora) + 0.005, ALEM) * fora, n)
    f.linhas += _contorno(q, onde, n)
    cima, baixo = v["recorte_cima"], v["recorte_baixo"]
    f.auto.update(recorte_comprimento_baixo=v["recorte_comprimento"], recorte_raio=0.0)
    if not (cima or baixo):
        return onde
    if p.forma not in COM_RECORTE:
        raise LigacaoInvalida(f"{obra.nome(ident)} não é um perfil I ou U: nele só valem o corte e a inclinação")
    if cima + baixo > p.h - SOBRA_NA_ALMA:
        raise LigacaoInvalida("os recortes tiram quase toda a alma")
    comprimentos = (v["recorte_comprimento"], v["recorte_comprimento"] if v["recorte_comprimento_baixo"] is None else v["recorte_comprimento_baixo"])
    raio = _raio(v, f, p, cima, baixo, min(c for c, tira in zip(comprimentos, (cima, baixo)) if tira))
    for tira, ate, v0, v1, lado in ((cima, comprimentos[0], p.h / 2 - cima, p.h / 2, "em cima"), (baixo, comprimentos[1], -p.h / 2, -p.h / 2 + baixo, "embaixo")):
        if not tira:
            continue
        if outra is not None and any(i == ident and (r0 + r1 > 0) == (v0 + v1 > 0) and np.linalg.norm(np.array(a) - outra[1]) < 0.05
                                     for i, a, _b, r0, r1, *_raio in outra[0].recortes):
            raise LigacaoInvalida(f"{outra[0].nome} já recorta esta ponta {lado}: mude o recorte lá")
        # o comprimento conta da quina mais avançada da mesa; a peça se descreve a partir do eixo
        da_mesa = max(1000 * (na_altura * b + na_largura * u) for u, b in q.secao if (b > 0) == (v0 + v1 > 0) and 1000 * abs(b) > p.h / 2 - p.tf - 0.1)
        precisa = da_mesa - min(0.0, *(na_altura * nivel + 1000 * na_largura * u for nivel in (v0, v1) for u, _b in q.secao)) + MINIMO
        if ate < precisa - 1e-6:
            raise LigacaoInvalida(f"o recorte {lado} pede pelo menos {math.ceil(precisa - 1e-6)} mm de comprimento" + ("" if precisa <= MINIMO + 0.1 else " com esta inclinação"))
        ate = ate - da_mesa
        if ate / 1000.0 > q.s1 - q.s0 - gl.TOCO:
            raise LigacaoInvalida(f"o recorte {lado} é mais comprido que a peça")
        fim = onde - ate / 1000.0 * fora
        f.recortes.append((ident, gl._t(onde), gl._t(fim), v0 / 1000, v1 / 1000, raio / 1000))  # noqa: SLF001
        fundo, borda = ((v0, v1) if lado == "em cima" else (v1, v0))
        no_plano = onde + (fundo / 1000 * na_altura) * fora + fundo / 1000 * altura
        f.linhas += [(gl._t(no_plano), gl._t(fim + fundo / 1000 * altura)),  # noqa: SLF001
                     (gl._t(fim + fundo / 1000 * altura), gl._t(fim + borda / 1000 * altura))]  # noqa: SLF001
    return onde


def _raio(v: dict, f, p, cima: float, baixo: float, comprimento: float) -> float:
    cortes = ((cima, p.tf), (baixo, p.tf))
    f.auto["recorte_raio"] = cr.raio_que_cabe(cortes, comprimento)
    if v["recorte_raio"] is None:
        return f.auto["recorte_raio"]
    cabe = max(0.0, min(cr.limite(cortes), comprimento - cr.SOBRA_RETA))
    if v["recorte_raio"] > cabe + 1e-6:
        raise LigacaoInvalida(f"o raio de {v['recorte_raio']:.0f} mm não cabe no canto do recorte; o maior é {math.floor(cabe):.0f} mm")
    return v["recorte_raio"]


def _contorno(q, ponto, n) -> list:
    from estructo.geometria.recorte_no_encontro import _contorno as contorno
    return contorno(q, ponto, n)
