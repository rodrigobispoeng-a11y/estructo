# CT-C5 — Calibrador dos redutores de rigidez: Pórtico ELU × ELS

Roteiro do E.8 (proposta, aguarda o Eng. Rodrigo). Convenções comuns: [README](README.md), seção 3.
Manifesto de rascunho: [manifestos/CT-C5-r01.manifesto.json](manifestos/CT-C5-r01.manifesto.json).
PLANEJAMENTO 19.4 ("redutores ELU/ELS") e 6.5; mapa, seção 5 (CT-C5: PC-14 / PC-02 / PC-07).

## 1. Objetivo e nível

Documentar como o TQS monta os dois pórticos (ELU com redutores, ELS com rigidez integral) e qual
E usa em cada um:
- numa mesma execução, **Pórtico ELU × Pórtico ELS** (PC-02 e PC-07: não é um parâmetro que se
  muda, é a leitura dos dois resultados);
- um par **ref** (redutores padrão: fonte cita 0,8 pilares, 0,4 vigas, 0,3 lajes; a conferir) ×
  **A** (redutores do ELU = 1,0), que muda **só o PC-14**.

Níveis VAL-02 (forças de vento), VAL-03 (deslocamentos, esforços), VAL-04 (γz, só perfil 2014).
Domínio ELEM.

## 2. Geometria

Edifício `CTC5`, **Modelo IV**, quatro pavimentos (+3,00, +6,00, +9,00, +12,00).

| Elemento | Posição (cm) | Seção (cm) |
|---|---|---|
| P1, P2, P3, P4 | (0, 0), (500, 0), (500, 500), (0, 500), em todos os lances | **25 na direção X × 40 na direção Y** |
| V1 a V4 (cada pavimento) | bordas P1–P2, P2–P3, P3–P4, P4–P1 | 15 × 50 |
| L1 (cada pavimento) | painel 5,00 × 5,00 | h = 10 cm |

```
 Planta (todos os pavimentos)            Elevação
   P4 +--+=====V3=====+--+ P3             pav 4 +========+  +12,00
      |  |            |  |                pav 3 +========+   +9,00
     V4  |    L1      | V2  5,00          pav 2 +========+   +6,00
      |  |  h = 10    |  |                pav 1 +========+   +3,00
   P1 +--+=====V1=====+--+ P2                  ////      ////
         pilares 25 (X) x 40 (Y)
```

## 3. Materiais e cargas

C30, granito. Em L1 de cada pavimento: **permanente adicional 0,10 tf/m²** e **acidental
0,20 tf/m²**. Vento com a configuração do README 3.4, ângulos **0° (+X) e 90° (+Y)**.

## 4. Configuração no TQS e execuções

Aqui **não** se usa a tabela 3.5 inteira: o calibrador é sobre o comportamento padrão. Ficam no
padrão da V22 (lidos, registrados, iguais nas duas): OFFRIG (PC-10), flexibilização (PC-11), MULAXI
(PC-12), divisor de torção (PC-13), diafragma (PC-15), ponderação da carga vertical no γz (PC-74),
limite do γz (PC-70). Desligados: efeito incremental, P-Delta, dinâmica, NLFG, SISEs.

| Execução (pasta) | PC-14 redutores do Pórtico ELU | Pórtico ELS |
|---|---|---|
| `CTC5-ref` | padrão da V22 (ler os três valores) | rigidez integral (ler se há opção) |
| `CTC5-A` | **1,0** em pilares, vigas (e lajes, se houver campo) | igual à ref |

Ler também o **E** de cada pórtico (PC-07).

## 5. Passo a passo no TQS (palavras do agente; a conferir no TQS)

1. Criar `CTC5` com quatro pavimentos de 3,00 m, Modelo IV, C30 granito, vento 0° e 90° (README 3.4).
2. Ler e anotar os critérios do pórtico (redutores, E de cada pórtico, MULAXI, OFFRIG,
   flexibilização) e de estabilidade global (limite do γz, carregamento vertical do γz).
3. Lançar o pavimento 1 (pilares 25 × 40, vigas de borda, laje com as cargas) e repetir até o 4.
4. Processar (pórticos ELU e ELS, estabilidade global) → `CTC5-ref`.
5. Copiar para `CTC5-A`; redutores do ELU = 1,0; reprocessar.

## 6. Listagens a extrair

Das duas: forças de vento por pavimento; deslocamentos horizontais por pavimento no Pórtico ELU e
no Pórtico ELS, nos dois ventos; relatório de estabilidade global (γz por direção e as parcelas
listadas); esforços na base de P1 no vento 0° (ELU).

## 7. Grandezas comparadas

Para v ∈ {ref, a}:

| Id | Grandeza | Caso | Nível | Tolerância |
|---|---|---|---|---|
| v-vento-x-pav4 | força de vento 0° no pavimento 4 | vento 0° | VAL-02 | TOL-VENTO-F |
| v-elu-ux-pav4, v-els-ux-pav4 | deslocamento X do pavimento 4, ELU e ELS | vento 0° | VAL-03 | TOL-DESL-ELEM |
| v-elu-uy-pav4, v-els-uy-pav4 | deslocamento Y do pavimento 4, ELU e ELS | vento 90° | VAL-03 | TOL-DESL-ELEM |
| v-gamaz-x, v-gamaz-y | γz por direção | combinação do γz | VAL-04 | TOL-GAMAZ-ELEM |
| v-p1-m-base-x | momento na base de P1 (ELU) | vento 0° | VAL-03 | TOL-REACA-M-ELEM |

## 8. Oráculo manual e verificações exatas

Sem forma fechada para os deslocamentos (pórtico espacial de quatro pavimentos), mas há relações
**exatas** entre as execuções, que valem para qualquer programa linear (E_ELU e E_ELS = módulos
lidos no TQS):

1. **Vento igual:** a força de vento de cada pavimento é a mesma em ref e A (os redutores não
   mudam ações).
2. **ELS igual:** os deslocamentos do Pórtico ELS são os mesmos em ref e A (o PC-14 só mexe no
   ELU).
3. **Proporção na variante A:** com todos os redutores iguais a 1,0, o Pórtico ELU só difere do
   ELS pelo módulo; como o deslocamento é inversamente proporcional a E quando todas as rigidezes
   escalam juntas: u_ELU,A = u_ELS × E_ELS / E_ELU, **em cada nó e em cada vento**. Se E_ELU = Eci
   e E_ELS = Ecs: u_ELU,A = 0,875 × u_ELS. Se a relação falhar, o ELU e o ELS do TQS diferem em
   mais alguma coisa (achado a registrar, D-17 P3).
4. **Limites na ref** (exatos para o trabalho das forças de vento, W = Σ F_k × u_k, porque a
   flexibilidade de um sistema linear cresce quando cada parcela de rigidez é dividida por um
   fator): sendo r_min o menor e r_max o maior fator aplicado a **qualquer** parcela de rigidez
   (ex.: vigas 0,4; pilares 0,8; mas r_max = 1,0 se a rigidez axial ou à torção não for reduzida,
   o que é provável e precisa ser lido no TQS),
   (E_ELS/E_ELU) / r_max ≤ W_ELU,ref / W_ELS ≤ (E_ELS/E_ELU) / r_min.
   Para um deslocamento isolado a relação costuma valer, mas não é garantida.
5. **γz:** γz da variante A ≤ γz da ref (estrutura mais rígida, mesmas cargas). E o γz listado
   pode ser recalculado a partir dos próprios valores listados pelo TQS:
   γz = 1/(1 − ΔM_tot,d/M_1,tot,d) (NBR 6118:2014 15.5.3), com ΔM_tot,d = Σ P_k,d × u_k (cargas
   verticais de cálculo de cada pavimento × deslocamento horizontal do pavimento) e M_1,tot,d =
   Σ F_k,d × z_k (forças horizontais de cálculo × altura). A ponderação das cargas verticais e
   horizontais é a lida no TQS (PC-74; e PC-91 se houver divisão por 1,4). Conferência de
   coerência das listagens, não oráculo independente.

Reprodução no Estructo: hoje não há separação ELU/ELS nem γz (PLANEJAMENTO 6.5); a variante A
(redutores 1,0, um só E) é a primeira reproduzível quando o solver existir. Limitação no
manifesto.

## 9. Riscos e dúvidas

- E de cada pórtico (D-17 P3); redutor de vigas 0,4 ou 0,5 (D-17 P6).
- γz × FAVt: comparar o γz, nunca o FAVt (D-17 P8).
- Diafragma no Modelo IV (PC-15) e transferência grelha → pórtico (PC-28): iguais nas duas
  execuções, não afetam as relações 1 a 4.
