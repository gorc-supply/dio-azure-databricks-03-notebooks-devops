"""Configura o Azure DevOps do Desafio 3 pela API REST, com token Microsoft Entra do `az login` (sem PAT).

Uso (a partir da raiz do repo):
  python tools/azdo.py vg          variable group vg-databricks-dev com OAuth M2M do service principal
  python tools/azdo.py pipeline    pipeline YAML dio-databricks-ci-cd + autorizações (variable group e fila Default)
  python tools/azdo.py policy      build validation obrigatória nos PRs para main
  python tools/azdo.py run [runJob]  dispara o pipeline na main (runJob=true liga o job no Databricks)
  python tools/azdo.py pr-criar <branch> "<título>"   abre PR da branch para main (a main só aceita PR)
  python tools/azdo.py pr-status <id>                 situação do PR e das políticas
  python tools/azdo.py pr-concluir <id>               merge (sem fast-forward) e apaga a branch de origem
  python tools/azdo.py desligar    limpeza: pipeline desabilitado (gatilhos param)
  python tools/azdo.py policy-desligar   limpeza: build validation da main desligada
  python tools/azdo.py status      resumo do que existe

Por que REST e não `az devops`: depois de ligar a organização ao diretório, a extensão azure-devops seguiu
recebendo TF400813, enquanto a REST aceita o mesmo usuário com o token do `az account get-access-token`
(ADR-003). O segredo do service principal nasce na CLI do Databricks e vai direto, em memória, para o corpo do
POST; não é impresso nem gravado em disco.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

ORG = os.environ.get("AZDO_ORG_URL", "https://dev.azure.com/gorc-supply")
PROJ = os.environ.get("AZDO_PROJECT", "dio-databricks")
REPO = os.environ.get("AZDO_REPO", "dio-databricks")
VG = "vg-databricks-dev"
PIPE = "dio-databricks-ci-cd"
SP_NOME = "sp-dio-dbx-cicd-003"
RG, WS = "rg-dio-dbx-dev-brs-003", "dbw-dio-dbx-dev-brs-003"
PERFIL = os.environ.get("DATABRICKS_PROFILE", "dio03")
AZDO_RESOURCE = "499b84ac-1321-427f-aa17-267ca6975798"  # ID público do Azure DevOps no Entra
EVID = Path(__file__).resolve().parents[1] / "evidencias"


def _az() -> str:
    return shutil.which("az") or shutil.which("az.cmd") or "az"


def _dbx() -> str:
    alt = Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft/WinGet/Packages" / \
        "Databricks.DatabricksCLI_Microsoft.Winget.Source_8wekyb3d8bbwe/databricks.exe"
    return shutil.which("databricks") or str(alt)


def sh(*args: str) -> str:
    return subprocess.run(args, check=True, capture_output=True, text=True, encoding="utf-8").stdout.strip()


_TOKEN: str | None = None


def api(method: str, path: str, body: dict | None = None, versao: str = "7.1") -> dict:
    global _TOKEN
    if _TOKEN is None:
        _TOKEN = sh(_az(), "account", "get-access-token", "--resource", AZDO_RESOURCE, "--query", "accessToken", "-o", "tsv")
    sep = "&" if "?" in path else "?"
    url = f"{ORG}/{path}{sep}api-version={versao}"
    req = urllib.request.Request(url, method=method, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Authorization": f"Bearer {_TOKEN}", "Content-Type": "application/json",
                                          "X-TFS-FedAuthRedirect": "Suppress"})
    try:
        with urllib.request.urlopen(req) as r:
            txt = r.read().decode("utf-8-sig")
            return json.loads(txt) if txt else {}
    except urllib.error.HTTPError as e:
        raise SystemExit(f"{method} {path} -> HTTP {e.code}: {e.read().decode('utf-8', 'replace')[:300]}") from None


def projeto() -> dict:
    return api("GET", f"_apis/projects/{PROJ}")


def repo_id() -> str:
    return api("GET", f"{PROJ}/_apis/git/repositories/{REPO}")["id"]


def vg_atual() -> dict | None:
    v = api("GET", f"{PROJ}/_apis/distributedtask/variablegroups?groupName={VG}", versao="7.1-preview.2")["value"]
    return v[0] if v else None


def pipeline_atual() -> dict | None:
    return next((p for p in api("GET", f"{PROJ}/_apis/pipelines")["value"] if p["name"] == PIPE), None)


def cmd_vg() -> None:
    host = "https://" + sh(_az(), "databricks", "workspace", "show", "-g", RG, "-n", WS, "--query", "workspaceUrl", "-o", "tsv")
    sps = json.loads(sh(_dbx(), "-p", PERFIL, "service-principals", "list", "--filter", f'displayName eq "{SP_NOME}"', "-o", "json"))
    sp_id, app_id = sps[0]["id"], sps[0]["applicationId"]
    # segredo OAuth com 2 dias de vida: o workspace é apagado hoje mesmo
    segredo = json.loads(sh(_dbx(), "-p", PERFIL, "service-principal-secrets-proxy", "create", sp_id,
                            "--lifetime", "172800s", "-o", "json"))["secret"]
    p = projeto()
    corpo = {
        "name": VG, "type": "Vsts",
        "description": f"OAuth M2M do {SP_NOME} para o bundle (Desafio 3)",
        "variables": {"DATABRICKS_HOST": {"value": host}, "DATABRICKS_CLIENT_ID": {"value": app_id},
                      "DATABRICKS_CLIENT_SECRET": {"value": segredo, "isSecret": True}},
        "variableGroupProjectReferences": [{"name": VG, "projectReference": {"id": p["id"], "name": p["name"]}}],
    }
    atual = vg_atual()
    vg = (api("PUT", f"_apis/distributedtask/variablegroups/{atual['id']}", corpo, "7.1-preview.2") if atual
          else api("POST", "_apis/distributedtask/variablegroups", corpo, "7.1-preview.2"))
    del segredo, corpo
    resumo = {k: ("<segredo>" if v.get("isSecret") else "<definido>") for k, v in vg["variables"].items()}
    linha = f"{vg['name']} (id {vg['id']}): {resumo}"
    (EVID / "08-variable-group.txt").write_text(linha + "\n", encoding="utf-8")
    print(linha)


def cmd_pipeline() -> None:
    p = pipeline_atual()
    if not p:
        p = api("POST", f"{PROJ}/_apis/pipelines", {
            "name": PIPE, "folder": "\\",
            "configuration": {"type": "yaml", "path": "/azure-pipelines.yml",
                              "repository": {"id": repo_id(), "type": "azureReposGit"}}})
    vg = vg_atual()
    fila = next(q for q in api("GET", f"{PROJ}/_apis/distributedtask/queues?queueName=Default", versao="7.1-preview.1")["value"])
    for tipo, rid in (("variablegroup", vg["id"]), ("queue", fila["id"])):
        api("PATCH", f"{PROJ}/_apis/pipelines/pipelinePermissions/{tipo}/{rid}",
            {"pipelines": [{"id": p["id"], "authorized": True}]}, "7.1-preview.1")
    print(f"pipeline {PIPE} id={p['id']} autorizado em {VG} e na fila Default")


def cmd_policy() -> None:
    rid, p = repo_id(), pipeline_atual()
    tipo = next(t for t in api("GET", f"{PROJ}/_apis/policy/types")["value"] if t["displayName"] == "Build")
    existentes = [c for c in api("GET", f"{PROJ}/_apis/policy/configurations")["value"] if c["type"]["id"] == tipo["id"]]
    if not existentes:
        api("POST", f"{PROJ}/_apis/policy/configurations", {
            "isEnabled": True, "isBlocking": True, "type": {"id": tipo["id"]},
            "settings": {"buildDefinitionId": p["id"], "displayName": "CI obrigatório no PR",
                         "queueOnSourceUpdateOnly": False, "manualQueueOnly": False, "validDuration": 0,
                         "scope": [{"repositoryId": rid, "refName": "refs/heads/main", "matchKind": "exact"}]}})
    linhas = [f"{c['type']['displayName']}: bloqueia={c['isBlocking']} ativo={c['isEnabled']} "
              f"branch={c['settings']['scope'][0]['refName']} pipeline={c['settings'].get('displayName')}"
              for c in api("GET", f"{PROJ}/_apis/policy/configurations")["value"]]
    (EVID / "08-politica-branch.txt").write_text("\n".join(linhas) + "\n", encoding="utf-8")
    print("\n".join(linhas))


def cmd_run(run_job: bool) -> None:
    p = pipeline_atual()
    r = api("POST", f"{PROJ}/_apis/pipelines/{p['id']}/runs", {
        "resources": {"repositories": {"self": {"refName": "refs/heads/main"}}},
        "templateParameters": {"runJob": str(run_job).lower()}})
    print(f"run {r['id']} {r['state']} -> {r['_links']['web']['href']}")


def cmd_pr_criar(branch: str, titulo: str) -> None:
    rid = repo_id()
    abertos = api("GET", f"{PROJ}/_apis/git/repositories/{rid}/pullrequests"
                  f"?searchCriteria.sourceRefName=refs/heads/{branch}&searchCriteria.status=active")["value"]
    pr = abertos[0] if abertos else api("POST", f"{PROJ}/_apis/git/repositories/{rid}/pullrequests", {
        "sourceRefName": f"refs/heads/{branch}", "targetRefName": "refs/heads/main", "title": titulo,
        "description": "Validado pela política de branch (pipeline dio-databricks-ci-cd)."})
    print(f"PR {pr['pullRequestId']} {pr['status']}: {pr['title']}")


def cmd_pr_status(pr_id: str) -> None:
    rid = repo_id()
    pr = api("GET", f"{PROJ}/_apis/git/repositories/{rid}/pullrequests/{pr_id}")
    art = f"vstfs:///CodeReview/CodeReviewId/{projeto()['id']}/{pr_id}"
    pols = api("GET", f"{PROJ}/_apis/policy/evaluations?artifactId={art}", versao="7.1-preview.1")["value"]
    print(f"PR {pr_id} {pr['status']} merge={pr.get('mergeStatus')} políticas={[p['status'] for p in pols]}")


def cmd_pr_concluir(pr_id: str) -> None:
    rid = repo_id()
    pr = api("GET", f"{PROJ}/_apis/git/repositories/{rid}/pullrequests/{pr_id}")
    pr = api("PATCH", f"{PROJ}/_apis/git/repositories/{rid}/pullrequests/{pr_id}", {
        "status": "completed", "lastMergeSourceCommit": pr["lastMergeSourceCommit"],
        "completionOptions": {"mergeStrategy": "noFastForward", "deleteSourceBranch": True,
                              "mergeCommitMessage": f"Merged PR {pr_id}: {pr['title']}"}})
    print(f"PR {pr_id} {pr['status']}")


def cmd_desligar() -> None:
    p = pipeline_atual()
    if not p:
        print("pipeline não existe")
        return
    d = api("GET", f"{PROJ}/_apis/build/definitions/{p['id']}")
    d["queueStatus"] = "disabled"
    print("queueStatus:", api("PUT", f"{PROJ}/_apis/build/definitions/{p['id']}", d)["queueStatus"])


def cmd_policy_desligar() -> None:
    """Limpeza: desliga a build validation da main (com o pipeline desabilitado, ela travaria qualquer PR)."""
    for c in api("GET", f"{PROJ}/_apis/policy/configurations")["value"]:
        if c["type"]["displayName"] == "Build" and c["isEnabled"]:
            c["isEnabled"] = False
            api("PUT", f"{PROJ}/_apis/policy/configurations/{c['id']}", c)
            print(f"policy {c['settings'].get('displayName')} desligada")


def cmd_status() -> None:
    vg, p = vg_atual(), pipeline_atual()
    print("variable group:", vg and {k: ("<segredo>" if v.get("isSecret") else "<definido>") for k, v in vg["variables"].items()})
    if p:
        d = api("GET", f"{PROJ}/_apis/build/definitions/{p['id']}")
        print(f"pipeline: {p['name']} id={p['id']} queueStatus={d.get('queueStatus')}")
    for c in api("GET", f"{PROJ}/_apis/policy/configurations")["value"]:
        print(f"policy: {c['type']['displayName']} ativa={c['isEnabled']} bloqueia={c['isBlocking']}")


if __name__ == "__main__":
    acao = sys.argv[1] if len(sys.argv) > 1 else "status"
    {"vg": cmd_vg, "pipeline": cmd_pipeline, "policy": cmd_policy, "desligar": cmd_desligar, "status": cmd_status,
     "policy-desligar": cmd_policy_desligar,
     "run": lambda: cmd_run(len(sys.argv) > 2 and sys.argv[2].lower() == "true"),
     "pr-criar": lambda: cmd_pr_criar(sys.argv[2], sys.argv[3]),
     "pr-status": lambda: cmd_pr_status(sys.argv[2]),
     "pr-concluir": lambda: cmd_pr_concluir(sys.argv[2])}[acao]()
