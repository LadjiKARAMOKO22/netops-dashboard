import app as app_module
from ansible_runner import classify_log_line, parse_recap


def test_recap_sans_erreur_est_un_succes():
    line = "web01 : ok=2 changed=0 unreachable=0 failed=0 skipped=0 rescued=0 ignored=0"
    assert classify_log_line(line) == "success"


def test_recap_avec_echec_est_une_erreur():
    assert classify_log_line("db01 : ok=1 changed=0 unreachable=0 failed=1 skipped=0") == "error"
    assert classify_log_line("web02 : ok=0 changed=0 unreachable=1 failed=0 skipped=0") == "error"


def test_lignes_ansible_classiques():
    assert classify_log_line("fatal: [web01]: FAILED! => {}") == "error"
    assert classify_log_line("fatal: [web02]: UNREACHABLE! => {}") == "error"
    assert classify_log_line("ok: [web01]") == "success"
    assert classify_log_line("changed: [web01]") == "success"
    assert classify_log_line("skipping: [web01]") == "warning"
    assert classify_log_line("PLAY [Test] ******") == "info"


def test_parse_recap():
    assert parse_recap("monitor01 : ok=3 changed=1 unreachable=0 failed=0") == ("monitor01", 0, 0)
    assert parse_recap("ok: [web01]") is None


def test_inventaire_ignore_les_sections_vars(tmp_path):
    hosts = tmp_path / "hosts.ini"
    hosts.write_text(
        "[webservers]\n"
        "web01 ansible_host=10.0.0.1 ansible_user=ubuntu\n"
        "\n"
        "[all:vars]\n"
        "ansible_python_interpreter=/usr/bin/python3\n"
    )
    machines = app_module.parse_inventory(str(hosts))
    assert machines == [{"name": "web01", "group": "webservers",
                         "ansible_host": "10.0.0.1", "ansible_user": "ubuntu"}]


def test_statut_des_machines_depuis_le_recap():
    app_module.host_status.clear()
    app_module.update_host_status([
        "web01 : ok=2 changed=0 unreachable=0 failed=0",
        "web02 : ok=0 changed=0 unreachable=1 failed=0",
    ], "2026-01-01T00:00:00")
    assert app_module.host_status["web01"]["reachable"] is True
    assert app_module.host_status["web02"]["reachable"] is False


def test_api_playbooks_liste_les_4_playbooks():
    client = app_module.app.test_client()
    names = {p["name"] for p in client.get("/api/playbooks").get_json()["playbooks"]}
    assert names == {"ping.yml", "update.yml", "deploy.yml", "check_disk.yml"}


def test_api_run_refuse_les_chemins():
    client = app_module.app.test_client()
    assert client.post("/api/run", json={"playbook": "../inventory/hosts.ini"}).status_code == 400
    assert client.post("/api/run", json={"playbook": "/etc/passwd"}).status_code == 400
    assert client.post("/api/run", json={}).status_code == 400
    assert client.post("/api/run", json={"playbook": "absent.yml"}).status_code == 404
