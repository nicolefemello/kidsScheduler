# KidsScheduler

**Gerador automatizado de escalas para o Ministério Infantil.**

Aplicação de terminal desenvolvida em Python para automatizar a organização das equipes de voluntários do Ministério Infantil. O sistema considera as habilitações, disponibilidades, características e regras de rodízio de cada voluntário para gerar escalas mensais de maneira estruturada e consistente.

O projeto busca reduzir o trabalho manual na organização das equipes, facilitar o gerenciamento das disponibilidades e garantir que as regras estabelecidas para cada setor sejam respeitadas.

## Funcionalidades

- **Geração automatizada:** distribuição dos voluntários entre os setores Red, Yellow e Green.
- **Gerenciamento de disponibilidade:** identificação de voluntários indisponíveis em cada domingo.
- **Distribuição inteligente:** aplicação de critérios de habilitação, categoria, gênero e desempenho.
- **Rodízio de voluntários:** consulta ao histórico de escalas para respeitar as regras de descanso e evitar repetições.
- **Gerenciamento de funções complementares:** distribuição de voluntários para recepção e plaquinha.
- **Controle de eventos:** configuração dos domingos sem Espaço Kids e da quantidade de cultos por domingo.
- **Validação independente:** verificação das regras de negócio antes de salvar a escala.
- **Exportação:** geração de arquivos CSV e JSON para consulta e armazenamento histórico.
- **Visualização no terminal:** apresentação organizada da escala mensal, dividida por data e setor.
- **Reprodutibilidade:** utilização opcional de uma seed para reproduzir o sorteio.

## Tecnologias

- Python 3.10+
- JSON
- CSV
- Dataclasses
- Unittest

O projeto utiliza exclusivamente bibliotecas da biblioteca padrão do Python, não exigindo dependências externas.

## Estrutura do projeto

```text
kidsScheduler/
│
├── main.py
├── voluntarios.example.json
│
├── modules/
│   ├── __init__.py
│   ├── models.py
│   ├── loader.py
│   ├── scheduler.py
│   ├── validator.py
│   └── exporter.py
│
├── tests/
│   ├── test_loader.py
│   ├── test_scheduler.py
│   └── test_validator.py
│
├── escalas/
│   └── (arquivos gerados localmente)
│
├── .gitignore
├── README.md
```

**Observação:** `voluntarios.json` é um arquivo de configuração local, criado a partir do exemplo disponibilizado. Os dados reais e os arquivos históricos não devem ser versionados no Git.

## Como executar

### 1. Pré-requisitos

- Python 3.10 ou superior.
- Git (opcional, para clonar o repositório).

### 2. Obter o projeto

Clone o repositório:

```bash
git clone <URL_DO_REPOSITORIO>
```

Entre na pasta:

```bash
cd kidsScheduler
```

### 3. Configurar o cadastro de voluntários

Copie o arquivo de exemplo:

```bash
cp voluntarios.example.json voluntarios.json
```

No Windows PowerShell:

```powershell
Copy-Item voluntarios.example.json voluntarios.json
```

Edite o arquivo `voluntarios.json` com os dados dos voluntários que utilizarão o sistema.

**Importante:** o arquivo `voluntarios.json` contém os dados operacionais e deve permanecer local, fora do controle de versão.

### 4. Executar

No terminal, execute:

```bash
python main.py
```

O programa solicitará:

1. Mês e ano da escala.
2. Domingos em que não haverá Espaço Kids.
3. Quantidade de cultos por domingo.
4. Voluntários indisponíveis em cada domingo.
5. Seed opcional para reproduzir o sorteio.

A mesma equipe atende todos os cultos de um domingo. Portanto, a quantidade de cultos é registrada, mas não multiplica o número de voluntários necessários.

## Regras de negócio

A geração da escala considera as regras específicas de cada setor e as restrições de participação dos voluntários.

### 1. Critérios gerais

- Somente voluntários com `status: "active"` e `type: "volunteer"` podem ser escalados.
- Líderes e voluntários inativos são excluídos da geração.
- Nenhum voluntário pode aparecer mais de uma vez no mês, independentemente do setor.
- Voluntários indisponíveis não podem ser escalados no domingo correspondente.
- A prioridade de distribuição segue a ordem **Red → Yellow → Green**.
- A distribuição é aleatória, respeitando os critérios de elegibilidade e as regras de negócio.
- Cada voluntário pode integrar apenas uma salinha no mesmo domingo.

### 2. Setor Red

- Uma pessoa por domingo.
- O voluntário deve estar ativo, disponível e habilitado para o setor.

### 3. Setor Yellow

- Um responsável e um auxiliar por domingo.
- Ambos devem possuir habilitação para suas respectivas funções.
- Duas pessoas da categoria Strong, de gêneros opostos, não podem formar a mesma equipe.

### 4. Setor Green

O setor Green atende crianças de 2 a 4 anos e possui os seguintes segmentos:

| Segmento            | Quantidade |
| ------------------- | ---------: |
| Piscina/Porta       |          1 |
| Brinquedos/Casinhas |          1 |
| Escorregadores      |          1 |
| Brinquedão          |          2 |
| Apoio               |   Variável |

**Quantidade mínima:**

- Demais domingos: pelo menos 5 voluntários.
- Segundo domingo do calendário: pelo menos 6 voluntários.

**Composição de adultos:**

A equipe deve atender a uma das seguintes condições:

- Pelo menos 2 adultos com desempenho High.
- Pelo menos 3 adultos, sendo 1 High e 2 Low.

A pessoa responsável pela Piscina/Porta deve ser adulta e integrar a composição mínima exigida.

**Brinquedão:**

- Exatamente 2 voluntários.
- Pelo menos um deles deve ser do gênero masculino.

**Apoio:**

- Os voluntários adicionais que ainda não tenham sido escalados podem ser distribuídos nessa função.
- No segundo domingo, existe preferência por voluntários do gênero masculino.

### 5. Funções complementares

Além das atividades nas salinhas, existem duas funções complementares:

- **Recepção:** uma pessoa habilitada, que também esteja escalada nas salinhas.
- **Plaquinha:** duas pessoas habilitadas, que também estejam escaladas nas salinhas.

Por segurança operacional, a pessoa da Recepção deve ser diferente das pessoas da Plaquinha.

Essas funções não representam novas vagas na escala: cada voluntário continua contabilizado apenas na sua salinha original.

### 6. Histórico e rodízio

Os arquivos CSV anteriores são utilizados para consultar o histórico de participação.

As regras de descanso incluem:

- Um voluntário que serviu no primeiro domingo de um mês não pode servir novamente no primeiro domingo do mês seguinte.
- Quem serviu no último domingo em que houve Espaço Kids no mês anterior não pode servir no primeiro domingo do mês atual.
- A partir do segundo domingo do mês atual, o voluntário poderá voltar a participar, desde que respeitadas as demais regras.
- A restrição considera a posição original do domingo no calendário, mesmo quando algum domingo não possui Espaço Kids.

A não repetição dentro do mesmo mês é obrigatória e não possui exceções.

## Cadastro de voluntários

O sistema utiliza um arquivo JSON para armazenar os voluntários e suas habilitações.

O leitor aceita os campos em inglês utilizados no cadastro atual e aliases antigos em português.

### Estrutura dos campos

| Campo           | Valores aceitos                        |
| --------------- | -------------------------------------- |
| `id`            | Identificador único                    |
| `name`          | Nome do voluntário                     |
| `status`        | `active` / `inactive`                  |
| `type`          | `volunteer` / `leader`                 |
| `category`      | `adult` / `strong`                     |
| `gender`        | `male` / `female`                      |
| `performance`   | `high` / `low`                         |
| `date_of_birth` | Data opcional, no formato `AAAA-MM-DD` |

### Exemplo de cadastro

```json
{
  "id": 1001,
  "name": "Pessoa Exemplo",
  "status": "active",
  "type": "volunteer",
  "category": "adult",
  "gender": "female",
  "performance": "high",
  "funcoes": {
    "red": true,
    "yellow": "responsavel",
    "green": true,
    "plaquinha": true,
    "recepcao": true
  }
}
```

O campo `yellow` aceita:

- `false`: não possui habilitação.
- `true`: pode atuar como responsável ou auxiliar.
- `"responsavel"`: habilitado somente como responsável.
- `"auxiliar"`: habilitado somente como auxiliar.
- `"ambos"`: habilitado para as duas funções.

O campo `funcoes` também contém as habilitações para Red, Green, Plaquinha e Recepção.

Um exemplo completo de cadastro está disponível em `voluntarios.example.json`.

## Arquivos gerados

As escalas são armazenadas localmente na pasta `escalas/`.

Para cada mês, são produzidos dois arquivos:

| Arquivo               | Finalidade                                                               |
| --------------------- | ------------------------------------------------------------------------ |
| `escala_AAAA_MM.csv`  | Consulta em planilhas e utilização como histórico nas próximas gerações. |
| `escala_AAAA_MM.json` | Armazenamento estruturado da escala.                                     |

Exemplo:

```text
escalas/
├── escala_2026_11.csv
├── escala_2026_11.json
├── escala_2026_12.csv
└── escala_2026_12.json
```

Antes de sobrescrever uma escala existente, o programa solicita confirmação.

**Validação:** os arquivos só são exportados depois que a escala completa passa por todas as validações obrigatórias. Caso alguma regra seja violada ou não seja possível encontrar uma distribuição válida, o programa informa o problema e não salva uma escala inválida.

## Algoritmo de geração

A distribuição dos voluntários utiliza backtracking, organizando a geração em três fases:

1. **Red:** seleção dos responsáveis pelo setor em todos os domingos.
2. **Yellow:** definição dos responsáveis e auxiliares, respeitando as restrições de composição.
3. **Green:** distribuição dos voluntários restantes entre os segmentos do setor.

O algoritmo realiza tentativas com diferentes combinações e utiliza podas por capacidade de voluntários e composição de adultos para evitar explorar combinações que não podem completar a escala.

A prioridade é preservar voluntários com habilitações mais específicas para os setores em que são mais necessários.

Ao final, uma etapa de validação independente verifica a escala inteira, incluindo disponibilidade, histórico, habilitações e ausência de repetições.

## Testes

O projeto utiliza `unittest` para verificar o comportamento dos módulos e as regras de negócio.

Para executar os testes, utilize:

```bash
python -m unittest discover -s tests -v
```

Os testes devem utilizar exclusivamente dados fictícios, sem depender do cadastro real ou do histórico operacional do Ministério Infantil.

## Privacidade e proteção de dados

Este projeto foi desenvolvido para auxiliar na organização de equipes de voluntários. Por isso, seus dados operacionais devem ser tratados com responsabilidade.

**O repositório público não deve conter informações reais dos voluntários ou históricos de participação.**

Os arquivos abaixo devem permanecer exclusivamente no ambiente local:

- `voluntarios.json`: cadastro real dos voluntários.
- `escalas/`: histórico mensal de participação.
- `output/`: arquivos de escalas geradas, caso esse diretório seja utilizado.
- Backups, logs e outros arquivos que possam conter informações pessoais.

Os arquivos de exemplo disponibilizados no repositório devem utilizar exclusivamente dados fictícios, destinados à demonstração e aos testes.

O `.gitignore` deve impedir que esses arquivos sejam adicionados acidentalmente ao controle de versão.

### Compromisso com a privacidade

O projeto não disponibiliza intencionalmente dados pessoais dos voluntários em seu repositório público. Cada organização que utilizar o sistema é responsável por manter seus próprios cadastros e históricos em ambiente adequado, controlar o acesso a essas informações e respeitar a legislação aplicável de proteção de dados.
