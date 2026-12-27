"""Revisões e snapshots imutáveis (H.4, PLANEJAMENTO 8.3). Sem Qt.

- Cada comando confirmado pelo `Historico` (H.2) avança a revisão do projeto (`Projeto.revisao`);
  os elementos criados ou alterados recebem essa revisão no próprio campo `revisao` (a revisão em
  que o conteúdo do elemento foi gravado). Desfazer devolve o elemento à revisão de antes, porque
  o conteúdo volta a ser o daquela revisão; a revisão do projeto continua subindo.
- `congelar` tira um `Snapshot` do edifício: texto JSON canônico (ordenado), o hash SHA-256 dele e
  a revisão de origem. Ninguém altera um snapshot: `edificio()` monta sempre uma cópia nova.
- Um resultado guarda a `Procedencia` (revisão e hash do snapshot que o gerou). Com o modelo em
  outra revisão, o resultado continua identificado pela revisão de origem; só vale como atual se o
  conteúdo for equivalente (mesmo hash), como pede a 8.3.

O hash segue o D-16 (qualquer alteração obriga o processamento global) e a mesma fronteira do
`estructo.processamento`: entra o edifício inteiro (nome, plantas, elementos, materiais, vento,
fundação, juntas) menos a documentação e o registro do processamento (`FORA_DA_ASSINATURA`:
anotações, folhas, processamento), mais todos os critérios do projeto e a norma do projeto (o
mesmo conjunto que a janela passa ao plano do D.2P; incluir os de outros edifícios é conservador).
Ficam de fora a contagem de revisões dos elementos e a ordem das listas de elementos; números
inteiros e reais iguais (1 e 1.0, 0.0 e −0.0) dão o mesmo hash. Materiais, regiões e incêndio do
projeto ainda não entram em cálculo nenhum e ficam fora; entram com o rastreio de dependências.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass

from estructo.processamento import FORA_DA_ASSINATURA, sem_desenho

ATUAL, DESATUALIZADO = "atual", "desatualizado"


def _canonico(valor):
    """Para o JSON canônico: tuplas viram listas (a ida e volta do arquivo faz o mesmo)."""
    if isinstance(valor, dict):
        return {k: _canonico(v) for k, v in valor.items()}
    if isinstance(valor, (list, tuple)):
        return [_canonico(v) for v in valor]
    return valor


def _numeros(valor):
    """Só para o hash: int e float iguais viram o mesmo float; −0.0 vira 0.0 (bool fica bool)."""
    if isinstance(valor, dict):
        return {k: _numeros(v) for k, v in valor.items()}
    if isinstance(valor, list):
        return [_numeros(v) for v in valor]
    if isinstance(valor, (int, float)) and not isinstance(valor, bool):
        return float(valor) + 0.0
    return valor


def _sem_revisao(dados: dict, copiar: bool = True) -> dict:
    """Tira o campo `revisao` e o deslocamento do título (anotação) dos elementos do conteúdo do hash.
    Outros campos chamados `revisao` (ex.: a das folhas emitidas) continuam. `copiar=False`: `dados` é de uso único
    (o `calcular_hash` acabou de montar) e é mudado no lugar, sem a cópia."""
    import copy
    if copiar:
        dados = copy.deepcopy(dados)
    e = dados["edificio"]
    elementos = [*e.get("pilares", []), *e.get("barras_metalicas", []), *e.get("nos_metalicos", []), *e.get("cargas_de_plano", [])]
    for pav in e.get("pavimentos", []):
        for nome in ("vigas", "lajes", "aberturas", "bordos", "furos_viga", "escadas", "blocos", "muros", "sapatas",
                     "tubuloes", "vigas_alavanca", "cortinas", "sondagens", "consolos"):
            elementos += pav.get(nome, [])
    for x in elementos:
        x.pop("revisao", None)
        for d in (x, *(x.get("estacas") or ())):               # SE.7b: o hash de quem não escolheu sondagem nem linha de tabela não muda
            if isinstance(d, dict) and d.get("sondagem") == "":   # as do muro são um dicionário só
                del d["sondagem"]
        for c in x.get("camadas") or ():
            if isinstance(c, dict) and c.get("linhas") == {}:
                del c["linhas"]
    elementos_sem = [sem_desenho(x) for x in elementos]       # campos de desenho fora (D-16, J.1g)
    for x, limpo in zip(elementos, elementos_sem):
        x.clear()
        x.update(limpo)
    for chave in FORA_DA_ASSINATURA:
        e.pop(chave, None)
    from estructo.modelo.pre_moldado import criterios_de_outro_tipo, sem_dados_inativos
    e = dados["edificio"] = sem_dados_inativos(e)
    fora = criterios_de_outro_tipo(e.get("tipo_estrutura"))      # PRE.3 e MET.21: o hash do moldado no local não muda
    dados["criterios"] = [c for c in dados["criterios"] if not c["chave"].startswith(fora)]
    e["pavimentos"] = [sem_desenho(p) for p in e.get("pavimentos", [])]   # cortes da planta são desenho
    e["pilares"] = sorted(e.get("pilares", []), key=lambda d: d["id"])
    if "barras_metalicas" in e:                              # MET.20c
        e["barras_metalicas"] = sorted(e["barras_metalicas"], key=lambda d: d["id"])
    if "nos_metalicos" in e:                                 # MET.20g
        e["nos_metalicos"] = sorted(e["nos_metalicos"], key=lambda d: d["id"])
    if "cargas_de_plano" in e:                               # MET.35
        e["cargas_de_plano"] = sorted(e["cargas_de_plano"], key=lambda d: d["id"])
    for pav in e.get("pavimentos", []):
        for nome in ("vigas", "lajes", "aberturas", "bordos", "furos_viga", "escadas", "blocos", "muros", "sapatas",
                     "tubuloes", "vigas_alavanca", "cortinas", "sondagens", "consolos"):
            pav[nome] = sorted(pav.get(nome, []), key=lambda d: d["id"])
        if not pav["consolos"]:                              # P.12e1c: o hash do edifício sem consolo não muda
            del pav["consolos"]
        if not pav["tubuloes"]:                              # SE.6b1: nem o do edifício sem tubulão
            del pav["tubuloes"]
    return _numeros(dados)


def conteudo(projeto, edificio, inteiro=None) -> dict:
    """`inteiro`: o edifício, quando `edificio` já é a cópia sem a documentação (`calcular_hash`)."""
    from estructo.cargas.guarda_corpos import lidas_pelo_calculo
    macros = lidas_pelo_calculo(inteiro or edificio)                     # AS.5
    criterios = sorted((asdict(c) for c in projeto.criterios),
                       key=lambda c: (c["escopo"], c["alvo"], c["chave"], c["id"]))
    return _canonico({"edificio": asdict(edificio), "criterios": criterios, "norma": projeto.norma,
                      **({"macros_no_calculo": macros} if macros else {})})


def calcular_hash(projeto, edificio) -> str:
    # IU.F6 (04/12/2026, interface fluida): o hash é o mesmo, sem a documentação no caminho. Os campos de
    # `FORA_DA_ASSINATURA` (documentos, folhas, desenhos...) saem do conteúdo do hash de qualquer jeito; aqui eles já
    # nem são convertidos (numa cópia rasa do edifício, vazios), e o conteúdo montado agora é mudado no lugar. No
    # edifício do Eng. Rodrigo a Deformada passava ~8 s só nisto, na linha da interface.
    import copy
    leve = copy.copy(edificio)
    for chave in FORA_DA_ASSINATURA:
        if hasattr(leve, chave):
            setattr(leve, chave, None)
    texto = json.dumps(_sem_revisao(conteudo(projeto, leve, edificio), copiar=False), sort_keys=True, ensure_ascii=False,
                       separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class Procedencia:
    revisao: int
    edificio_id: str
    hash: str


@dataclass(frozen=True)
class Snapshot:
    revisao: int
    edificio_id: str
    hash: str
    texto: str          # JSON canônico (com as revisões dos elementos)

    @property
    def procedencia(self) -> Procedencia:
        return Procedencia(self.revisao, self.edificio_id, self.hash)

    def dados(self) -> dict:
        """Cópia nova do conteúdo congelado, a cada chamada."""
        return json.loads(self.texto)

    def edificio(self):
        """Edifício reconstruído do snapshot (objeto novo a cada chamada)."""
        from estructo.modelo import arquivo_provisorio as arq
        bruto = {"formato": arq.FORMATO, "versao_formato": arq.VERSAO_FORMATO,
                 "projeto": {"edificios": [self.dados()["edificio"]]}}
        return arq.de_dicionario(bruto).edificios[0]


def congelar(projeto, edificio_id: str) -> Snapshot:
    e = next((x for x in projeto.edificios if x.id == edificio_id), None)
    if e is None:
        raise KeyError(f"edifício {edificio_id} não existe")
    texto = json.dumps(conteudo(projeto, e), sort_keys=True, ensure_ascii=False, separators=(",", ":"),
                       allow_nan=False)
    return Snapshot(projeto.revisao, e.id, calcular_hash(projeto, e), texto)


def estado(procedencia: Procedencia, projeto) -> str:
    """ATUAL se o modelo de agora tem o mesmo conteúdo do snapshot de origem; senão DESATUALIZADO
    (o resultado continua identificado pela revisão de origem)."""
    e = next((x for x in projeto.edificios if x.id == procedencia.edificio_id), None)
    if e is None:
        return DESATUALIZADO
    return ATUAL if calcular_hash(projeto, e) == procedencia.hash else DESATUALIZADO


def marcar_revisao(edificio, dif, revisao: int) -> None:
    """Chamado pelo `Historico` ao confirmar: elementos criados e alterados ganham a revisão nova,
    no modelo e na cópia `depois` guardada na diferença (para o refazer devolver a mesma revisão)."""
    from estructo.modelo.comandos import localizar
    for e in dif.criados:
        e.objeto.revisao = revisao
    for e in dif.alterados:
        e.depois.revisao = revisao
        localizar(edificio, e.id)[3].revisao = revisao
