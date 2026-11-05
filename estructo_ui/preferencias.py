"""Preferências do usuário do programa (D.1), gravadas em `QSettings` sob `preferencias/`.

São preferências da interface, não dados do projeto: nada aqui entra em `estructo/` nem no
arquivo do projeto. Em particular, `perfil_unidades` daqui é só o perfil **sugerido para projetos
novos** (e o que a barra de estado mostra sem projeto aberto); o perfil de um projeto existente
fica no próprio projeto (`Projeto.perfil_unidades`) e não muda quando a preferência muda.

Leitura tolerante: valor ausente, de tipo errado ou fora da lista permitida volta ao padrão, e a
chave corrigida fica em `Preferencias.corrigidas` (a janela de configurações pode avisar). Nunca
levanta exceção por causa de um arquivo de configurações estragado.
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from pathlib import Path

from PySide6.QtCore import QSettings, QStandardPaths

from estructo.exportacao.camadas_tqs import TipoDesenho
from estructo.unidades import PERFIL_PADRAO, PERFIS

PREFIXO = "preferencias"

# Idiomas dos rótulos. Só português por enquanto; a estrutura (código BCP 47 → nome) fica pronta
# para quando houver arquivos de tradução. Nada é traduzido no D.1.
IDIOMAS: dict[str, str] = {"pt-BR": "Português (Brasil)"}
IDIOMA_PADRAO = "pt-BR"

# Temas. Os tokens de `estructo_ui/tema/` só têm o claro; o escuro aparece desabilitado.
TEMAS: dict[str, str] = {"claro": "Claro", "escuro": "Escuro"}
TEMAS_DISPONIVEIS: tuple[str, ...] = ("claro",)
TEMA_PADRAO = "claro"

# Pastas padrão dos diálogos de arquivo
TIPOS_PASTA: dict[str, str] = {
    "projetos": "Projetos",
    "bibliotecas": "Bibliotecas do escritório",
    "exportacoes": "Exportações",
}

# Recuperação automática
RECUPERACAO_ATIVA_PADRAO = True
INTERVALO_PADRAO_MIN = 10
INTERVALO_MINIMO_MIN = 1
INTERVALO_MAXIMO_MIN = 120


# Tabelas de conversão de camadas CAD (D.2.2). São configuração do escritório/usuário, não dado de
# engenharia do projeto: guarda-se só o CAMINHO do LAYERST.DAT e a codificação escolhida, por tipo
# de desenho, sob "preferencias/camadas_cad/<tipo>/". O conteúdo do arquivo nunca é copiado (nem
# para cá, nem para o projeto); é relido do disco a cada abertura.
CODIFICACOES_CAMADAS: dict[str, str] = {
    "": "Detectar automaticamente",
    "cp1252": "Windows (cp1252)",
    "utf-8": "UTF-8",
}


@dataclass(frozen=True)
class OrigemTabelaCamadas:
    """De onde vem a tabela de camadas de um tipo de desenho (só o caminho; o arquivo é só lido)."""
    tipo: TipoDesenho
    caminho: str
    codificacao: str = ""   # "" = detectar; senão uma das chaves de CODIFICACOES_CAMADAS


def pasta_documentos() -> str:
    """Pasta Documentos do usuário (padrão das pastas de projetos, bibliotecas e exportações)."""
    local = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DocumentsLocation)
    return local or str(Path.home())


def pasta_recuperacao_padrao() -> str:
    """Pasta local (não sincronizada) para as cópias de recuperação."""
    base = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.GenericDataLocation)
    return str(Path(base or Path.home()) / "EstructoCalc" / "Estructo" / "recuperacao")


@dataclass(frozen=True)
class ValoresPreferencias:
    perfil_unidades: str = PERFIL_PADRAO
    idioma: str = IDIOMA_PADRAO
    tema: str = TEMA_PADRAO
    pastas: dict[str, str] = field(default_factory=dict)
    recuperacao_ativa: bool = RECUPERACAO_ATIVA_PADRAO
    recuperacao_intervalo_min: int = INTERVALO_PADRAO_MIN
    recuperacao_pasta: str = ""

    def com(self, **mudancas) -> "ValoresPreferencias":
        return replace(self, **mudancas)


def valores_padrao() -> ValoresPreferencias:
    return ValoresPreferencias(pastas={t: pasta_documentos() for t in TIPOS_PASTA},
                               recuperacao_pasta=pasta_recuperacao_padrao())


def _pasta_valida(valor) -> bool:
    return isinstance(valor, str) and bool(valor.strip()) and Path(valor).is_absolute()


class Preferencias:
    """Lê e grava as preferências num `QSettings` (o mesmo da janela principal)."""

    def __init__(self, configuracoes: QSettings) -> None:
        self.configuracoes = configuracoes
        self.corrigidas: list[str] = []
        self.corrigidas_camadas: list[str] = []

    # --- leitura tolerante ------------------------------------------------------------
    def _valor(self, chave: str):
        return self.configuracoes.value(f"{PREFIXO}/{chave}")

    def _texto(self, chave: str, padrao: str, permitidos) -> str:
        valor = self._valor(chave)
        if valor is None:
            return padrao
        if isinstance(valor, str) and valor in permitidos:
            return valor
        self.corrigidas.append(chave)
        return padrao

    def _booleano(self, chave: str, padrao: bool) -> bool:
        valor = self._valor(chave)
        if valor is None:
            return padrao
        if isinstance(valor, bool):
            return valor
        if isinstance(valor, str) and valor.strip().lower() in ("true", "false"):
            return valor.strip().lower() == "true"     # formato ini grava bool como texto
        self.corrigidas.append(chave)
        return padrao

    def _inteiro(self, chave: str, padrao: int, minimo: int, maximo: int) -> int:
        valor = self._valor(chave)
        if valor is None:
            return padrao
        try:
            if isinstance(valor, bool) or isinstance(valor, float) and not valor.is_integer():
                raise ValueError
            numero = int(str(valor).strip())
        except (TypeError, ValueError):
            self.corrigidas.append(chave)
            return padrao
        if not minimo <= numero <= maximo:
            self.corrigidas.append(chave)
            return padrao
        return numero

    def _pasta(self, chave: str, padrao: str) -> str:
        valor = self._valor(chave)
        if valor is None:
            return padrao
        if _pasta_valida(valor):
            return valor
        self.corrigidas.append(chave)
        return padrao

    def ler(self) -> ValoresPreferencias:
        self.corrigidas = []
        padrao = valores_padrao()
        return ValoresPreferencias(
            perfil_unidades=self._texto("perfil_unidades", padrao.perfil_unidades, PERFIS),
            idioma=self._texto("idioma", padrao.idioma, IDIOMAS),
            # tema guardado que ainda não existe nos tokens (ex.: "escuro") também volta ao claro
            tema=self._texto("tema", padrao.tema, TEMAS_DISPONIVEIS),
            pastas={t: self._pasta(f"pastas/{t}", padrao.pastas[t]) for t in TIPOS_PASTA},
            recuperacao_ativa=self._booleano("recuperacao/ativa", padrao.recuperacao_ativa),
            recuperacao_intervalo_min=self._inteiro("recuperacao/intervalo_min", padrao.recuperacao_intervalo_min,
                                                    INTERVALO_MINIMO_MIN, INTERVALO_MAXIMO_MIN),
            recuperacao_pasta=self._pasta("recuperacao/pasta", padrao.recuperacao_pasta),
        )

    # --- gravação ---------------------------------------------------------------------
    def gravar(self, valores: ValoresPreferencias) -> None:
        """Grava após validar; valor inválido é erro de programação (a janela não deixa passar)."""
        if valores.perfil_unidades not in PERFIS:
            raise ValueError(f"perfil de unidades desconhecido: {valores.perfil_unidades}")
        if valores.idioma not in IDIOMAS:
            raise ValueError(f"idioma indisponível: {valores.idioma}")
        if valores.tema not in TEMAS_DISPONIVEIS:
            raise ValueError(f"tema indisponível: {valores.tema}")
        if not INTERVALO_MINIMO_MIN <= valores.recuperacao_intervalo_min <= INTERVALO_MAXIMO_MIN:
            raise ValueError(f"intervalo fora de {INTERVALO_MINIMO_MIN} a {INTERVALO_MAXIMO_MIN} min")
        for tipo in TIPOS_PASTA:
            if not _pasta_valida(valores.pastas.get(tipo)):
                raise ValueError(f"pasta de {TIPOS_PASTA[tipo]} inválida: {valores.pastas.get(tipo)!r}")
        if not _pasta_valida(valores.recuperacao_pasta):
            raise ValueError(f"pasta de recuperação inválida: {valores.recuperacao_pasta!r}")
        c = self.configuracoes
        c.setValue(f"{PREFIXO}/perfil_unidades", valores.perfil_unidades)
        c.setValue(f"{PREFIXO}/idioma", valores.idioma)
        c.setValue(f"{PREFIXO}/tema", valores.tema)
        for tipo in TIPOS_PASTA:
            c.setValue(f"{PREFIXO}/pastas/{tipo}", valores.pastas[tipo])
        c.setValue(f"{PREFIXO}/recuperacao/ativa", bool(valores.recuperacao_ativa))
        c.setValue(f"{PREFIXO}/recuperacao/intervalo_min", int(valores.recuperacao_intervalo_min))
        c.setValue(f"{PREFIXO}/recuperacao/pasta", valores.recuperacao_pasta)
        c.sync()

    # --- tabelas de camadas CAD (D.2.2) -------------------------------------------------
    def ler_camadas_cad(self) -> dict[TipoDesenho, OrigemTabelaCamadas]:
        """Origens gravadas, por tipo. Leitura tolerante: caminho que não é texto absoluto é
        ignorado (vai para `corrigidas_camadas`); codificação desconhecida volta a "detectar"."""
        self.corrigidas_camadas: list[str] = []
        origens: dict[TipoDesenho, OrigemTabelaCamadas] = {}
        for tipo in TipoDesenho:
            base = f"camadas_cad/{tipo.value}"
            caminho = self._valor(f"{base}/caminho")
            if caminho is None:
                continue
            if not _pasta_valida(caminho):
                self.corrigidas_camadas.append(f"{base}/caminho")
                continue
            codificacao = self._valor(f"{base}/codificacao")
            if codificacao is None:
                codificacao = ""
            elif not isinstance(codificacao, str) or codificacao not in CODIFICACOES_CAMADAS:
                self.corrigidas_camadas.append(f"{base}/codificacao")
                codificacao = ""
            origens[tipo] = OrigemTabelaCamadas(tipo, caminho, codificacao)
        return origens

    def gravar_camadas_cad(self, origem: OrigemTabelaCamadas) -> None:
        if not isinstance(origem.tipo, TipoDesenho):
            raise TypeError("tipo deve ser TipoDesenho")
        if not _pasta_valida(origem.caminho):
            raise ValueError(f"caminho da tabela de camadas inválido: {origem.caminho!r}")
        if origem.codificacao not in CODIFICACOES_CAMADAS:
            raise ValueError(f"codificação desconhecida: {origem.codificacao!r}")
        base = f"{PREFIXO}/camadas_cad/{origem.tipo.value}"
        self.configuracoes.setValue(f"{base}/caminho", origem.caminho)
        self.configuracoes.setValue(f"{base}/codificacao", origem.codificacao)
        self.configuracoes.sync()

    def remover_camadas_cad(self, tipo: TipoDesenho) -> None:
        self.configuracoes.remove(f"{PREFIXO}/camadas_cad/{TipoDesenho(tipo).value}")
        self.configuracoes.sync()

    # --- usos ---------------------------------------------------------------------------
    def pasta_para_dialogo(self, tipo: str) -> str:
        """Pasta inicial do diálogo de arquivo do tipo. Pasta configurada que não existe mais
        (rede desligada, pendrive) cai na pasta Documentos, sem mudar a preferência gravada."""
        if tipo not in TIPOS_PASTA:
            raise KeyError(f"tipo de pasta desconhecido: {tipo}")
        pasta = self.ler().pastas[tipo]
        return pasta if Path(pasta).is_dir() else pasta_documentos()


__all__ = [
    "CODIFICACOES_CAMADAS", "OrigemTabelaCamadas",
    "IDIOMAS", "TEMAS", "TEMAS_DISPONIVEIS", "TIPOS_PASTA", "INTERVALO_MINIMO_MIN", "INTERVALO_MAXIMO_MIN",
    "Preferencias", "ValoresPreferencias", "valores_padrao", "pasta_documentos", "pasta_recuperacao_padrao",
]
