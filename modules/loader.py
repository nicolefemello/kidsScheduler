"""Leitura e validação do cadastro e do histórico de escalas CSV."""

from __future__ import annotations

import csv
import json
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

from .models import Voluntario


@dataclass(frozen=True, slots=True)
class RegistroHistorico:
    data: date
    numero_domingo: int
    voluntario_id: int
    voluntario_nome: str
    setor: str
    funcao: str


def carregar_voluntarios(caminho: str | Path) -> list[Voluntario]:
    caminho = Path(caminho)
    if not caminho.exists():
        raise FileNotFoundError(f"Arquivo de voluntários não encontrado: {caminho}")

    try:
        with caminho.open("r", encoding="utf-8") as arquivo:
            dados = json.load(arquivo)
    except json.JSONDecodeError as exc:
        raise ValueError(f"JSON inválido em {caminho}: {exc}") from exc

    if not isinstance(dados, list):
        raise ValueError("O arquivo voluntarios.json precisa conter uma lista JSON.")

    voluntarios: list[Voluntario] = []
    ids_vistos: set[int] = set()
    for indice, item in enumerate(dados, start=1):
        try:
            voluntario = Voluntario.from_dict(item)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"Erro no cadastro do registro #{indice}: {exc}") from exc

        if not voluntario.nome:
            raise ValueError(f"O voluntário de ID {voluntario.id} está sem nome.")
        if voluntario.id in ids_vistos:
            raise ValueError(f"ID duplicado no cadastro: {voluntario.id}.")
        ids_vistos.add(voluntario.id)
        voluntarios.append(voluntario)

    return voluntarios


def carregar_historico(pasta_escalas: str | Path) -> list[RegistroHistorico]:
    """Lê os CSVs anteriores. CSV malformado interrompe a geração por segurança."""
    pasta = Path(pasta_escalas)
    if not pasta.exists():
        return []

    registros: list[RegistroHistorico] = []
    for arquivo in sorted(pasta.glob("escala_*.csv")):
        try:
            with arquivo.open("r", encoding="utf-8-sig", newline="") as f:
                leitor = csv.DictReader(f)
                campos = set(leitor.fieldnames or [])
                obrigatorios = {"data", "numero_domingo", "voluntario_id"}
                if not obrigatorios.issubset(campos):
                    raise ValueError(
                        f"Cabeçalho inválido. Esperado ao menos: {', '.join(sorted(obrigatorios))}."
                    )

                for numero_linha, linha in enumerate(leitor, start=2):
                    try:
                        data = datetime.strptime(linha["data"], "%Y-%m-%d").date()
                        voluntario_id = int(linha["voluntario_id"])
                        numero_domingo = int(linha["numero_domingo"])
                        nome = linha.get("voluntario_nome") or linha.get("nome") or "(nome não registrado)"
                        setor = linha.get("setor") or linha.get("area") or ""
                        funcao = linha.get("funcao") or ""
                        registros.append(
                            RegistroHistorico(
                                data=data,
                                numero_domingo=numero_domingo,
                                voluntario_id=voluntario_id,
                                voluntario_nome=nome,
                                setor=setor,
                                funcao=funcao,
                            )
                        )
                    except (TypeError, ValueError, KeyError) as exc:
                        raise ValueError(
                            f"Linha {numero_linha} inválida no arquivo {arquivo.name}: {linha!r} ({exc})"
                        ) from exc
        except OSError as exc:
            raise OSError(f"Não foi possível ler o histórico {arquivo}: {exc}") from exc
        except ValueError as exc:
            raise ValueError(f"Histórico inconsistente em {arquivo.name}: {exc}") from exc

    return registros


def _registros_mes_anterior(
    historico: list[RegistroHistorico], ano: int, mes: int
) -> list[RegistroHistorico]:
    if mes == 1:
        ano_anterior, mes_anterior = ano - 1, 12
    else:
        ano_anterior, mes_anterior = ano, mes - 1

    return [
        registro
        for registro in historico
        if registro.data.year == ano_anterior and registro.data.month == mes_anterior
    ]


def ids_do_primeiro_domingo_mes_anterior(
    historico: list[RegistroHistorico], ano: int, mes: int
) -> set[int]:
    """IDs que serviram no 1º domingo do mês imediatamente anterior."""
    return {
        registro.voluntario_id
        for registro in _registros_mes_anterior(historico, ano, mes)
        if registro.numero_domingo == 1
    }


def ids_do_ultimo_domingo_mes_anterior(
    historico: list[RegistroHistorico], ano: int, mes: int
) -> set[int]:
    """IDs que serviram na última data escalada do mês imediatamente anterior."""
    registros = _registros_mes_anterior(historico, ano, mes)
    if not registros:
        return set()

    ultima_data = max(registro.data for registro in registros)
    return {
        registro.voluntario_id
        for registro in registros
        if registro.data == ultima_data
    }


def ids_bloqueados_no_primeiro_domingo(
    historico: list[RegistroHistorico], ano: int, mes: int
) -> set[int]:
    """Aplica as duas regras mensais: 1º→1º e último domingo→1º do mês seguinte."""
    return (
        ids_do_primeiro_domingo_mes_anterior(historico, ano, mes)
        | ids_do_ultimo_domingo_mes_anterior(historico, ano, mes)
    )
