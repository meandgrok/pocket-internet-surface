"""OIX component: boot. Executed into server.py's namespace (see server.py); not imported on its own."""
from __future__ import annotations


_CURRENT_HOST: ContextVar[Host | None] = ContextVar("pocket_go_host", default=None)


BLOTTER_BANKS = {
    "detective": BlotterBank(
        slug="detective",
        kind="hunt",
        environment="hunt",
        mouth="detective",
        q_name="hunt",
        look_mark="on the pad",
        look_miss="nothing on the pad matches ",
        search_ph="hunt a word",
        search_btn="hunt",
    ),
    "librarian": BlotterBank(
        slug="librarian",
        kind="blot",
        environment="stacks",
        mouth="librarian",
        q_name="blot",
        look_mark="on the shelf",
        look_miss="nothing on the shelf matches ",
        search_ph="a note, a title",
        search_btn="look",
    ),
    "developer": BlotterBank(
        slug="developer",
        kind="dev",
        environment="developer",
        mouth="developer",
        q_name="grep",
        look_mark="in the dev notes",
        look_miss="nothing in the dev notes matches ",
        search_ph="grep the dev notes",
        search_btn="grep",
        ref_compact=True,
        faces_full=True,
    ),
    # GAMEMAKER_BANK 20261022: CU (old name Charlie) notes master bin -> _notes\gamemaker.rosebin
    "gamemaker": BlotterBank(
        slug="gamemaker",
        kind="gm",
        environment="gamemaker",
        mouth="charlie",
        q_name="gm",
        look_mark="in the game notes",
        look_miss="nothing in the game notes matches ",
        search_ph="a game note",
        search_btn="look",
    ),
}


if __name__ == "__main__":
    print(f"pocket-go  http://{HOST}:{PORT}/   start={HOSTS_ROOT / START_NAME}  hosts={sorted(discover_hosts().keys())}")
    _srv = ThreadingHTTPServer((HOST, PORT), Handler)
    cite_prewarm_start()  # CITE_CACHE
    _srv.serve_forever()
