# Central de avisos e erros — contrato para as frentes (P.13)

Regra do Eng. Rodrigo (13/11/2026 14h22, Cuiabá), para o app todo:

- **Erro grave** bloqueia o processamento global. São os erros de consistência do modelo, como laje sem viga de
  apoio (C-03), viga solta no espaço (C-04), pilar sem apoio (C-05) e escada não apoiada (C-09 a C-11). O elemento fica
  lançado, com marcador na planta.
- **Erro** e **aviso** aparecem depois do processamento, numa lista única, a Central, que aponta o que mudar no
  projeto. Use erro quando o resultado não serve como está (viga não dimensionada, taxa de armadura elevada) e aviso
  quando serve mas pede atenção (escada fora do conforto).

## Formato (`estructo/avisos.py`, sem Qt)

```python
from estructo import avisos as av

av.Aviso(
    codigo="VIG-01",          # estável, prefixo da frente (VIG-, PIL-, LAJ-, BLO-, ESC-, MUR-, ANA-, ENC-; C- é da consistência)
    gravidade=av.ERRO,        # av.ERRO_GRAVE, av.ERRO ou av.AVISO
    mensagem="V12 (Tipo): armadura de flexão acima da taxa máxima (4 % de Ac).",   # frase pronta para o usuário
    elemento_id=viga.id,      # o link: clicar na Central seleciona o elemento e leva a ele; None = aviso do edifício
    origem=av.VIGAS,          # a frente ou etapa: "consistência", "análise", "lajes", "vigas", "pilares", "fundações",
                              # "escadas", "muros" (ou o nome da frente nova)
    pavimento_id=pav.id,      # opcional: planta do marcador
    ponto=(x, y),             # opcional: ponto do marcador na planta (m)
)
```

- A mensagem já sai pronta, em português, com vírgula decimal e o nome do elemento. Ela cita o item da norma quando
  houver, sem reproduzir o texto da norma.
- `Aviso.chave` (origem:código:elemento:planta) é a identidade estável, usada para lembrar o que o usuário já marcou
  como ciente.
- `para_dicionario` e `de_dicionario` gravam a Central no registro do processamento.

## Como cada frente entrega

```python
central.registrar(av.VIGAS, lista_de_avisos)   # troca a lista anterior dessa origem (reprocessar não acumula)
```

- Cada frente expõe uma função pura `avisos_de_<frente>(projeto, edificio, resultados) -> list[Aviso]`, sem Qt e com
  teste de oráculo. Exemplos prontos: `avisos_de_consistencia(edificio)`, que converte as regras C-01 a C-11 em erro
  grave ou aviso, e `avisos_das_escadas(projeto, edificio)`, que gera o ESC-01 de conforto pelos critérios.
  `modelo.enchimentos.avisos_de_enchimentos(projeto, edificio, resultados)` gera os ENC-01 a ENC-05 (faixa maciça
  das aberturas, peça fora da laje, sobreposta, corte abaixo do mínimo, laje com fôrma sem enchimentos).
  `pilares.avisos.avisos_de_pilares(projeto, edificio, resultados)` gera os PIL-01 a PIL-04, PIL-06 e PIL-09, com
  `resultados` = {(id do pilar, id da planta do lance): ResultadoPilar ou a exceção do dimensionamento}.
- `bloqueia_processamento(avisos)` ou `Central.bloqueia_processamento()` diz se há erro grave. O Processar consulta
  isso antes de rodar o global.
- Classifiquem os erros de cada frente em erro grave, erro ou aviso. Só a consistência do modelo é erro grave. Um erro
  que só aparece com o resultado (dimensionamento, flecha, estabilidade) é erro ou aviso.

## Próximos passos (frente J/P)

- P.13b: painel da Central na tela, com lista filtrável por gravidade, origem e planta. O clique seleciona o elemento
  e leva à planta, e o marcador aparece na planta.
- P.13c: o Processar junta as listas das frentes e grava a Central no registro do processamento.
