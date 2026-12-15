# Localização ótima de transformadores em propriedades rurais

Programa em Python (interface gráfica, um único arquivo) que calcula:

1. a **localização ótima do transformador** pelo método do momento elétrico (centroide ponderado pela demanda);
2. a **potência comercial** do transformador;
3. o **dimensionamento dos condutores** de cada ramal (capacidade de corrente e queda de tensão);
4. uma **memória de cálculo** com as fórmulas e os números de cada etapa.

Baseado na dissertação de Rogério Silva da Cunha (UFU, 2004) e no artigo *Ideal Transformer Location in Rural Properties* (AUPEC 2003). Revitalizado com auxílio de IA generativa; ver o artigo associado (SENDI 2027).

## Requisitos

- Python 3.8 ou superior, com **tkinter** (já vem no instalador oficial do Python para Windows e macOS).
- Nenhum pacote externo.

No Linux, se faltar o tkinter: `sudo apt install python3-tk`.

## Como executar

```
python transformador_rural_gui.py
```

No Windows, também funciona dar duplo clique no arquivo ou abrir no VS Code e clicar em *Run*.

## Como usar

1. **Parâmetros do projeto:** informe tensão, simultaneidade, folga, sobrecarga e queda de tensão máxima (padrão da dissertação: 7%).
2. **Tipo de coordenada:**
   - *Metros (X, Y):* posições em metros em relação a uma origem qualquer.
   - *GPS (latitude/longitude):* graus decimais. Escolha **Norte/Sul** e **Leste/Oeste** nos seletores (no Brasil, em geral Sul e Oeste). O primeiro ponto vira a origem e os demais são convertidos para metros.
3. **Centros de carga:** para cada ponto informe nome, posição, demanda (kVA), fator de potência, tipo de circuito (monofásico 2 fios, monofásico 3 fios ou trifásico) e **para onde o ramal segue**: o transformador ou outro centro de carga. Essa ligação define como a demanda é acumulada ao longo do ramal.
4. Clique em **Calcular**.
5. O resultado mostra a posição ótima (X0, Y0 ou latitude/longitude), a potência comercial recomendada e, por ramal, comprimento, corrente, bitola, queda de tensão e custo.
6. Botões auxiliares:
   - **Ampliar mapa:** mapa das cargas e do transformador em janela maior.
   - **Ver cálculos:** memória de cálculo em abas (dados, localização, transformador, condutores), com opção de copiar ou salvar em `.txt`.
   - **Copiar** e **Google Maps:** copia o resultado e abre a posição ótima no mapa (modo GPS).

## Exemplos para conferir

Os botões de exemplo carregam os problemas resolvidos da dissertação (Tab. 3.6 e Tab. 3.8). A tela indica **CONFERE** quando o resultado coincide com o valor publicado.

| Exemplo | X0 (m) | Y0 (m) |
|---|---|---|
| Tab. 3.6 | 24,50 | 48,00 |
| Tab. 3.8 | 20,25 | 56,50 |

## Limitações (leia antes de usar em projeto real)

- O centroide minimiza a soma **ponderada dos quadrados das distâncias** (demanda × distância²). Não minimiza diretamente o comprimento de condutor nem o custo total.
- Distâncias em **linha reta**: relevo, cercas e estradas não são considerados.
- As tabelas de condutores (ampacidade, resistência, reatância e custo) vêm da dissertação e reproduzem um catálogo de fabricante de **2003**. Confira com o catálogo atual, a NBR 5410, a NBR 14039 e a edição vigente da ND-5.1 da CEMIG.
- A tabela de custos só vai até 397,5 MCM; acima disso o programa mostra "n/d".
- A validação foi numérica, contra exemplos publicados. Não houve teste em propriedade real.
- O resultado é apoio ao projeto e **não substitui a avaliação de um engenheiro responsável**.

## Referências

- Cunha, R. S. da. *Localização ótima de transformadores em propriedades rurais* (dissertação de mestrado). Universidade Federal de Uberlândia, 2004.
- Cunha, R. S. da; Camacho, J. R.; Guimarães Jr., S. C. *Ideal Transformer Location in Rural Properties*. AUPEC, 2003.

## Autores

Samuel Ferreira Amaral (discente) e José Roberto Camacho (orientador) — Faculdade de Engenharia Elétrica, Universidade Federal de Uberlândia, LEAPSE.

## Licença

A definir com o orientador.
