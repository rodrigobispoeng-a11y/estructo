# Inventário: ProCalc (protensão)

**08/11/2026 • Item E.1g do ROADMAP • leitura da pasta do PC, sem editar o projeto de origem**

## 1. Origem e versão

| | |
|---|---|
| Repositório | Não há repositório no GitHub nem `.git` na pasta |
| Pasta conferida | `D:\OneDrive\PROJETOS\.PROGRAMAÇÃO\ProCalc`, só leitura |
| Pilha | Nenhuma: a pasta não tem código |

## 2. Conteúdo

A pasta tem só arquivos de referência para o desenho de protensão:

| Arquivo | O que é |
|---|---|
| `00040503-ARM-PASSIVA-TQS.dxf`, `00040504-…`, `00040514-…` | Armadura passiva de vigas protendidas, exportada pelo TQS (obra 0004) |
| `00040503.DXF`, `00040504.DXF`, `00040514.DXF` | Desenhos das mesmas vigas, exportados pelo TQS |
| `PRO0004E.DXF`, `PRO0004T.DXF` | Elevação e planta dos cabos, exportadas pelo TQS |
| `006-SCO-PE-ARM-VIG-PRO-R00.DXF` | Prancha de armação de vigas protendidas do escritório |
| `exemplo-final.PDF` | Exemplo da prancha final esperada |

Os DXFs do TQS são os mesmos que o VigaCalc usa em `assets/protensao/exemplo/` (inventário do FNSvigas, seção 7).

## 3. Unidades e sinais

Não se aplica: não há cálculo. As unidades e as camadas dos DXFs são as do TQS e já foram lidas pelo `protensao_tqs.py` do VigaCalc.

## 4. Testes rodados

Não há testes. Confirma o PLANEJAMENTO 9: o ProCalc "não demonstra motor de protensão".

## 5. Dependências e licenças

Nenhuma.

## 6. Cópias divergentes

O motor de protensão da família está no VigaCalc (`protensao_*.py`, monocordoalha engraxada), que já leu estes DXFs. O ProCalc é o material de partida desse trabalho.

## 7. O que não entra no Estructo

- Os DXFs exportados pelo TQS são **saídas do TQS** de uma obra: ficam no `estructo-baselines`, nunca neste repositório.
- A prancha `006-SCO-PE-ARM-VIG-PRO-R00.DXF` e o `exemplo-final.PDF` são material do escritório. Só com liberação, como o `LAYERST.DAT`.

## 8. Veredito

| Componente | Veredito | Condição e gate |
|---|---|---|
| DXFs do TQS | **Referência** para o desenho de protensão (G11) e para o leitor de DXF de protensão | Ficam no `estructo-baselines`. O leitor vem do VigaCalc (`protensao_tqs.py`), com testes em DXF sintético |
| Prancha e PDF do escritório | **Referência** do produto final | Só com liberação do Eng. Rodrigo |
| Código | — | Não existe. O motor de protensão vem do VigaCalc |
