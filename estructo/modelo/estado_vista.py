"""Estado de uma vista 3D guardado no projeto (Vistas salvas e itens da compatibilização; pedido do Eng. Rodrigo de
28/11/2026, «como as vistas do Trimble Connect»). Sem Qt.

O estado é um dicionário serializável (vai para o arquivo do projeto como está):
- `corte`: {} sem corte; {"tipo": "plano", "ponto", "normal", "direcao"} (X, Y, Z ou Livre, o botão que o criou);
  {"tipo": "caixa", "minimo", "maximo"}; {"tipo": "regiao", "planos": [[ponto, normal], …], "titulo", "direcao"}
  (o corte da planta levado ao 3D, J.1q). Pontos e vetores em m, no sistema do edifício.
- `modo` e `pavimento`: o modo do 3D (isolado, vizinhos, edifício; `cena3d.MODOS`) e o pavimento ativo ("" = nenhum).
- `ocultos`, `isolados` (None = sem isolamento), `transparentes`, `opacidades` {chave: 0,05–1} e `cores`
  {chave: [r, g, b] de 0 a 1}: o ocultar, isolar, transparência e cor da vista (I.4, I.6), por elemento ou por peça
  («elemento@planta#n», decisão de 28/11/2026).
- `fantasma` e `opacidade_modelos` (fatia 2, 28/11/2026): o modo fantasma e o «Ajustar transparência» (0,05 a 1).
- `exibicao` (25/12/2026): o estilo de exibição (`estilo3d.EXIBICOES`).
- `ifc_ocultos`: ids dos IFC das disciplinas escondidos na vista (o olho do painel Modelos). IFC que não está na
  lista aparece; IFC carregado depois da vista salva aparece.
A câmera fica fora do estado, no formato de `anotacoes.CAMPOS_CAMERA` (o mesmo da anotação).
"""
from __future__ import annotations

import math

from estructo.estilo3d import EXIBICOES, OPACIDADE_MINIMA, OPACO

# os modos de `cena3d.MODOS` (a cena importa a geometria, que importa o modelo: aqui as classes da cena vêm na hora)
MODOS_3D = ("isolado", "vizinhos", "edificio")

DIRECOES_PLANO = ("X", "Y", "Z", "Livre")
TIPOS_CORTE = ("plano", "caixa", "regiao")
CAMPOS_ESTADO = ("corte", "modo", "pavimento", "ocultos", "isolados", "transparentes", "opacidades", "cores",
                 "ifc_ocultos", "fantasma", "opacidade_modelos", "exibicao")


def _vetor(v) -> tuple[float, float, float]:
    return tuple(float(c) for c in v)


def _vetor_valido(v) -> bool:
    return (isinstance(v, (list, tuple)) and len(v) == 3
            and all(isinstance(c, (int, float)) and not isinstance(c, bool) and math.isfinite(c) for c in v))


# --- corte -----------------------------------------------------------------------------------------------------
def corte_para_dados(corte, direcao: str = "") -> dict:
    """O corte da cena como dicionário do arquivo. `direcao`: o botão do plano (X, Y, Z ou Livre) ou, na região,
    para onde se olha."""
    from estructo.cena3d import CaixaCorte, PlanoCorte, RegiaoCorte
    if corte is None:
        return {}
    if isinstance(corte, PlanoCorte):
        return {"tipo": "plano", "ponto": _vetor(corte.ponto), "normal": _vetor(corte.normal),
                "direcao": direcao if direcao in DIRECOES_PLANO else "Livre"}
    if isinstance(corte, CaixaCorte):
        dados = {"tipo": "caixa", "minimo": _vetor(corte.minimo), "maximo": _vetor(corte.maximo)}
        if corte.eixos is not None:                     # caixa livre (28/11/2026): os eixos dela
            dados["eixos"] = [_vetor(e) for e in corte.eixos]
        return dados
    if isinstance(corte, RegiaoCorte):
        return {"tipo": "regiao", "planos": [[_vetor(p.ponto), _vetor(p.normal)] for p in corte.planos_],
                "titulo": corte.titulo, "direcao": _vetor(corte.direcao)}
    raise TypeError(f"corte desconhecido: {type(corte).__name__}")


def corte_de_dados(dados: dict):
    """O inverso de `corte_para_dados`: o corte da cena (None sem corte)."""
    from estructo.cena3d import CaixaCorte, PlanoCorte, RegiaoCorte
    if not dados:
        return None
    tipo = dados.get("tipo")
    if tipo == "plano":
        return PlanoCorte(_vetor(dados["ponto"]), _vetor(dados["normal"]))
    if tipo == "caixa":
        eixos = dados.get("eixos")
        return CaixaCorte(_vetor(dados["minimo"]), _vetor(dados["maximo"]),
                          tuple(_vetor(e) for e in eixos) if eixos else None)
    if tipo == "regiao":
        return RegiaoCorte(tuple(PlanoCorte(_vetor(p), _vetor(n)) for p, n in dados["planos"]),
                           str(dados.get("titulo", "")), _vetor(dados.get("direcao", (0.0, 1.0, 0.0))))
    raise ValueError(f"corte desconhecido: {tipo}")


def validar_corte(dados) -> list[str]:
    if dados in (None, {}):
        return []
    if not isinstance(dados, dict) or dados.get("tipo") not in TIPOS_CORTE:
        return ["corte inválido."]
    tipo = dados["tipo"]
    if tipo == "plano":
        if not (_vetor_valido(dados.get("ponto")) and _vetor_valido(dados.get("normal"))):
            return ["plano de corte sem ponto ou normal."]
        if all(c == 0 for c in dados["normal"]):
            return ["plano de corte com normal nula."]
        if dados.get("direcao", "Livre") not in DIRECOES_PLANO:
            return [f"plano de corte com direção desconhecida ({dados.get('direcao')})."]
    elif tipo == "caixa":
        if not (_vetor_valido(dados.get("minimo")) and _vetor_valido(dados.get("maximo"))):
            return ["caixa de corte sem mínimo ou máximo."]
        if any(dados["minimo"][i] >= dados["maximo"][i] for i in range(3)):
            return ["caixa de corte vazia."]
        eixos = dados.get("eixos")
        if eixos is not None:
            if not (isinstance(eixos, (list, tuple)) and len(eixos) == 3 and all(_vetor_valido(e) for e in eixos)):
                return ["caixa de corte livre sem os três eixos."]
            try:
                corte_de_dados(dados)
            except ValueError:
                return ["caixa de corte livre com eixos que não são unitários e ortogonais."]
    else:
        planos = dados.get("planos")
        if not isinstance(planos, list) or not planos or not all(
                isinstance(p, (list, tuple)) and len(p) == 2 and _vetor_valido(p[0]) and _vetor_valido(p[1])
                and any(c != 0 for c in p[1]) for p in planos):
            return ["região de corte com planos inválidos."]
    return []


# --- câmera ----------------------------------------------------------------------------------------------------
def camera_de_dados(c: dict):
    """A câmera guardada (anotação ou vista salva; campo de visão em graus, escala = altura visível em m)."""
    from estructo.cena3d import Camera
    return Camera(alvo=_vetor(c["foco"]), posicao=_vetor(c["posicao"]), cima=_vetor(c["cima"]),
                  ortogonal=bool(c.get("ortogonal", False)), campo_visao=math.radians(float(c.get("campo", 45.0))),
                  escala_ortogonal=float(c.get("escala", 10.0)))


# --- estado ----------------------------------------------------------------------------------------------------
def estado_padrao() -> dict:
    return {"corte": {}, "modo": "edificio", "pavimento": "", "ocultos": [], "isolados": None, "transparentes": [],
            "opacidades": {}, "cores": {}, "ifc_ocultos": [], "fantasma": False, "opacidade_modelos": 1.0,
            "exibicao": OPACO}


def estado_da_cena(cena, direcao_plano: str = "", ifc_ocultos=()) -> dict:
    """O estado da cena 3D para guardar (listas ordenadas: o mesmo estado dá o mesmo arquivo)."""
    return {"corte": corte_para_dados(cena.corte, direcao_plano), "modo": cena.modo,
            "pavimento": cena.pavimento_ativo or "", "ocultos": sorted(cena.ocultos),
            "isolados": None if cena.isolados is None else sorted(cena.isolados),
            "transparentes": sorted(cena.transparentes),
            "opacidades": {k: float(v) for k, v in sorted(cena.opacidades.items()) if k in cena.transparentes},
            "cores": {k: [float(c) for c in v] for k, v in sorted(cena.cores.items())},
            "ifc_ocultos": sorted(ifc_ocultos), "fantasma": bool(getattr(cena, "fantasma", False)),
            "opacidade_modelos": float(getattr(cena, "opacidade_modelos", 1.0)),
            "exibicao": getattr(cena, "exibicao", OPACO)}


def completar(estado: dict | None) -> dict:
    """Estado com todos os campos (o que falta fica no padrão: vista do edifício inteiro, sem corte)."""
    saida = estado_padrao()
    saida.update({k: v for k, v in (estado or {}).items() if k in CAMPOS_ESTADO})
    return saida


def _lista_de_textos(v) -> bool:
    return isinstance(v, (list, tuple)) and all(isinstance(i, str) for i in v)


def validar_estado(estado) -> list[str]:
    """Erros do estado guardado (vazio = estado válido; {} = sem estado, vale a vista como está)."""
    if estado in (None, {}):
        return []
    if not isinstance(estado, dict):
        return ["estado da vista inválido."]
    erros = []
    desconhecidos = sorted(set(estado) - set(CAMPOS_ESTADO))
    if desconhecidos:
        erros.append(f"estado da vista com campos desconhecidos: {', '.join(desconhecidos)}.")
    erros += validar_corte(estado.get("corte", {}))
    if estado.get("modo", "edificio") not in MODOS_3D:
        erros.append(f"modo do 3D desconhecido ({estado.get('modo')}).")
    if not isinstance(estado.get("pavimento", ""), str):
        erros.append("pavimento ativo inválido.")
    for campo in ("ocultos", "transparentes", "ifc_ocultos"):
        if not _lista_de_textos(estado.get(campo, [])):
            erros.append(f"{campo} inválidos.")
    isolados = estado.get("isolados")
    if isolados is not None and not _lista_de_textos(isolados):
        erros.append("isolados inválidos.")
    opac = estado.get("opacidades", {})
    if not isinstance(opac, dict) or not all(
            isinstance(k, str) and isinstance(v, (int, float)) and OPACIDADE_MINIMA <= v <= 1.0 for k, v in opac.items()):
        erros.append(f"opacidades inválidas (de {OPACIDADE_MINIMA:g} a 1).")
    if not isinstance(estado.get("fantasma", False), bool):
        erros.append("modo fantasma inválido.")
    om = estado.get("opacidade_modelos", 1.0)
    if isinstance(om, bool) or not isinstance(om, (int, float)) or not OPACIDADE_MINIMA <= om <= 1.0:
        erros.append(f"transparência dos modelos inválida (de {OPACIDADE_MINIMA:g} a 1).")
    if estado.get("exibicao", OPACO) not in tuple(EXIBICOES):
        erros.append(f"estilo de exibição desconhecido ({estado.get('exibicao')}).")
    cores = estado.get("cores", {})
    if not isinstance(cores, dict) or not all(
            isinstance(k, str) and _vetor_valido(v) and all(0.0 <= c <= 1.0 for c in v) for k, v in cores.items()):
        erros.append("cores inválidas (três componentes de 0 a 1).")
    return erros


def estado_do_arquivo(estado: dict | None) -> dict:
    """Estado lido do arquivo: listas de 3 números voltam a tuplas (cores e vetores do corte)."""
    if not estado:
        return {}
    saida = dict(estado)
    if isinstance(saida.get("cores"), dict):
        saida["cores"] = {k: tuple(v) if isinstance(v, list) else v for k, v in saida["cores"].items()}
    corte = saida.get("corte")
    if isinstance(corte, dict) and corte:
        corte = dict(corte)
        for k in ("ponto", "normal", "minimo", "maximo"):
            if isinstance(corte.get(k), list):
                corte[k] = tuple(corte[k])
        if isinstance(corte.get("direcao"), list):
            corte["direcao"] = tuple(corte["direcao"])
        if isinstance(corte.get("planos"), list):
            corte["planos"] = [[tuple(p), tuple(n)] for p, n in corte["planos"]]
        saida["corte"] = corte
    return saida
