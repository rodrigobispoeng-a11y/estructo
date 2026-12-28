"""Avisos das vigas na Central de avisos e erros (P.13, regra do Eng. Rodrigo de 13/11/2026). Sem Qt.

Cada viga calculada no processamento entra como um `ResultadoVigaEdificio` (dimensionamento do V.5, flechas do V.4b ou
o motivo de não ter sido dimensionada). `avisos_de_vigas` traduz isso no formato comum (`estructo.avisos.Aviso`):

- ERRO (o resultado não serve como está):
  - VIG-01 viga não dimensionada (leitura dos esforços ou dimensionamento recusados);
  - VIG-02 armadura de flexão acima da máxima, As + As′ > 4 % Ac (17.3.5.2.4);
  - VIG-03 bielas comprimidas da cortante, VSd > VRd2 (17.4.2.2);
  - VIG-04 interação cortante e torção, VSd/VRd2 + TSd/TRd2 > 1 (17.7.2.2);
  - VIG-05 flecha acima do limite da Tabela 13.3 (13.3);
  - VIG-07 abertura de fissuras acima do limite da Tabela 13.4 (17.3.3, V.4b2a);
  - VIG-08 frequência natural abaixo de 1,2·fcrit (23.3, Tabela 23.1, V.4b2c);
  - VIG-09 furo a menos de máx(5 cm; 2c) da face da viga (13.2.5.1, V.6c4a);
  - VIG-10 região do furo que não resiste pelo modelo de dois banzos (13.2.5.1, V.6c4b1);
  - VIG-11 furo que corta a armadura longitudinal da viga (13.2.5.1 d, V.6c4b2);
  - VIG-13 trecho com momento e nenhuma barra na face tracionada (18.3.2.3.1, D-2707);
  - VIG-14 lado de apoio com menos armadura de cima que a pedida na face (17.2.2, 17.3.5.2.1, D-4451);
- AVISO (serve, mas pede atenção): VIG-06, os avisos do dimensionamento, das flechas e da fissuração, juntos numa linha por viga,
  sem os que já saíram como ERRO; VIG-12, a armadura de cima da viga pré-moldada diferente da usada na calculadora da
  ligação com o pilar (NBR 9062, PRE.6c).

Erro grave fica só com a consistência do modelo (`avisos.avisos_de_consistencia`). O marcador vai no meio do eixo da
viga, na planta do pavimento.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from estructo import avisos as av
from estructo.vigas.dimensionamento import ResultadoViga
from estructo.vigas.fissuracao import FissuracaoViga
from estructo.vigas.servico import AVISO_MODAL, FlechaVao, VibracaoViga


@dataclass(frozen=True)
class ResultadoVigaEdificio:
    """O que o processamento guardou de uma viga do pavimento."""
    pavimento_id: str
    viga_id: str
    dimensionamento: ResultadoViga | None = None
    flechas: tuple[FlechaVao, ...] = field(default_factory=tuple)
    erro: str | None = None           # motivo de não ter sido dimensionada
    fissuracao: FissuracaoViga | None = None
    vibracao: VibracaoViga | None = None
    sem_barra: tuple[str, ...] = ()   # trechos com momento e nenhuma barra (`armacao.sem_barra`, D-2707)
    falta_no_apoio: tuple[str, ...] = ()       # lados de apoio com menos aço em cima que o pedido (`armacao.falta_no_apoio`, D-4451)
    ligacao: tuple[str, ...] = ()     # PRE.6c: a armadura de cima não é a da ligação calculada


def _n(v: float, casas: int = 2) -> str:
    return f"{v:.{casas}f}".replace(".", ",")


def _localizar(edificio, pavimento_id: str, viga_id: str):
    pav = next((p for p in edificio.pavimentos if p.id == pavimento_id), None)
    viga = next((v for v in pav.vigas if v.id == viga_id), None) if pav is not None else None
    return pav, viga


def _meio(viga) -> tuple[float, float] | None:
    pts = [tuple(p) for p in getattr(viga, "pontos", []) or []]
    if len(pts) < 2:
        return None
    comp = [((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5 for a, b in zip(pts, pts[1:])]
    alvo, acum = sum(comp) / 2, 0.0
    for (a, b), c in zip(zip(pts, pts[1:]), comp):
        if acum + c >= alvo - 1e-12 and c > 0:
            t = (alvo - acum) / c
            return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
        acum += c
    return pts[0]


def avisos_de_vigas(projeto, edificio, resultados) -> list[av.Aviso]:
    """Lista da origem «vigas» para a Central (ver o cabeçalho). `resultados`: `ResultadoVigaEdificio` de cada viga
    calculada; `projeto` fica na assinatura comum das frentes."""
    saida: list[av.Aviso] = []
    for r in resultados:
        pav, viga = _localizar(edificio, r.pavimento_id, r.viga_id)
        nome = f"{viga.nome if viga is not None else r.viga_id} ({pav.nome if pav is not None else r.pavimento_id})"
        ponto = _meio(viga) if viga is not None else None

        def novo(codigo, gravidade, texto):
            saida.append(av.Aviso(codigo, gravidade, f"{nome}: {texto}", r.viga_id, av.VIGAS, r.pavimento_id, ponto))

        d = r.dimensionamento
        if r.erro is not None or d is None:
            novo("VIG-01", av.ERRO, f"viga não dimensionada ({r.erro or 'sem resultado do processamento'}).")
            d = None
        textos: list[str] = []
        ja_erro: list[str] = []                   # marcas dos avisos do motor que já viraram ERRO acima
        if d is not None:
            taxa = [s for s in d.flexao if s.resultado.excede_as_max]
            if taxa:
                novo("VIG-02", av.ERRO, "armadura de flexão acima da máxima, 4 % de Ac (17.3.5.2.4), em "
                     + ", ".join(f"{s.rotulo} (As + As′ = {_n(s.resultado.as_adotada + s.resultado.as_comp)} cm², "
                                 f"máx. {_n(s.resultado.as_max)} cm²)" for s in taxa) + ": aumente a seção.")
                ja_erro.append("4 % Ac")
            bielas = [t for t in d.cortante if not t.cortante.ok]
            if bielas:
                novo("VIG-03", av.ERRO, "bielas comprimidas da cortante esmagam, VSd > VRd2 (17.4.2.2), no "
                     + ", ".join(f"vão {t.vao} (VSd = {_n(t.vsd, 1)} kN)" for t in bielas) + ": aumente a seção.")
                ja_erro.append("maior que VRd2")
            torcao = [t for t in d.cortante if t.torcao is not None and not t.torcao.ok]
            if torcao:
                novo("VIG-04", av.ERRO, "cortante com torção acima da resistência das bielas (17.7.2.2), no "
                     + ", ".join(f"vão {t.vao} (interação {_n(t.torcao.interacao)})" for t in torcao)
                     + ": aumente a seção.")
                ja_erro.append("17.7.2.2")
            perto = [f for f in d.furos if not f.ok_borda]
            if perto:
                novo("VIG-09", av.ERRO, "furo perto demais da face da viga (13.2.5.1): "
                     + ", ".join(f"{f.furo.nome} a {_n(f.borda, 1)} cm, mínimo {_n(f.borda_min, 1)} cm" for f in perto)
                     + ": mova o furo.")
                ja_erro.append("menos que máx(5 cm; 2c)")
            cortam = [f for f in d.furos if f.ok_borda and f.corta_barra]
            if cortam:
                novo("VIG-11", av.ERRO, "furo corta a armadura longitudinal (13.2.5.1 d): "
                     + ", ".join(f"{f.furo.nome} em {_n(-f.folga_real, 1)} cm" for f in cortam) + ": mova o furo.")
                ja_erro.append("corta a armadura longitudinal da viga")
            fracos = [f for f in d.furos if not f.resiste]
            if fracos:
                avisos_furos = [t for f in fracos for t in dict.fromkeys(t for a in f.armaduras for t in a.avisos)]
                novo("VIG-10", av.ERRO, "a seção com o furo não resiste (13.2.5.1, modelo de dois banzos): "
                     + " ".join(avisos_furos))
                ja_erro += avisos_furos
            if r.sem_barra:
                novo("VIG-13", av.ERRO, "trecho sem barra na face tracionada (18.3.2.3.1): " + "; ".join(r.sem_barra)
                     + ": detalhe à mão as barras do trecho, use outra bitola ou aumente a seção.")
            if r.falta_no_apoio:
                novo("VIG-14", av.ERRO, "armadura de cima menor que a pedida na face do apoio (17.2.2, 17.3.5.2.1): "
                     + "; ".join(r.falta_no_apoio) + ". Aumente as barras do apoio.")
            textos += [a for a in d.avisos if not any(m in a for m in ja_erro)]
        excedidas = [f for f in r.flechas if not f.ok]
        if excedidas:
            novo("VIG-05", av.ERRO, "flecha acima do limite (13.3, Tabela 13.3), no "
                 + ", ".join(f"vão {f.indice} ({_n(f.a_verif * 1000, 1)} mm, limite {_n(f.lim * 1000, 1)} mm)"
                             for f in excedidas) + ".")
        for f in r.flechas:
            textos += [f"vão {f.indice}: {a}" for a in f.avisos]
        if r.fissuracao is not None:
            abertas = r.fissuracao.excedidas
            if abertas:
                novo("VIG-07", av.ERRO, "abertura de fissuras acima do limite (17.3.3.2, Tabela 13.4) em "
                     + ", ".join(f"{s.rotulo} ({_n(s.wk, 3)} mm, limite {_n(s.resultado.wk_lim, 1)} mm)"
                                 for s in abertas) + ": aumente a armadura ou use barras mais finas.")
            textos += [a for a in r.fissuracao.avisos if not a.startswith("Abertura de fissuras de")]
        if r.vibracao is not None:
            vb = r.vibracao
            if not vb.passa:
                novo("VIG-08", av.ERRO, f"vibração excessiva (23.3, Tabela 23.1): frequência natural de {_n(vb.f)} Hz "
                     f"({vb.governa}) abaixo do mínimo de {_n(vb.f_min)} Hz (1,2·fcrit, nunca menos de 3 Hz): aumente a rigidez.")
            textos += [a for a in vb.avisos if not a.startswith("Frequência natural de")]
            if not vb.modal:
                textos.append(AVISO_MODAL)
        for texto in r.ligacao:
            novo("VIG-12", av.AVISO, texto)
        unicos = list(dict.fromkeys(textos))
        if unicos:
            novo("VIG-06", av.AVISO, " ".join(unicos))
    return saida


def registrar(central: av.Central, projeto, edificio, resultados) -> list[av.Aviso]:
    """Troca a lista da origem «vigas» na Central (reprocessar não acumula) e devolve os avisos registrados."""
    lista = avisos_de_vigas(projeto, edificio, resultados)
    central.registrar(av.VIGAS, lista)
    return lista


__all__ = ["ResultadoVigaEdificio", "avisos_de_vigas", "registrar"]
