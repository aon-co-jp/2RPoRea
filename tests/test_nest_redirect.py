from torporea.inventory import inventory
from torporea.reaxt_gen import render

SRC = """import { Controller, Get, Redirect } from '@nestjs/common';
@Controller('docs')
export class DocsController {
  @Get('old')
  @Redirect('/docs/new', 301)
  old() {}
  @Get('home')
  @Redirect('https://example.com')
  home() {}
  @Get('plain')
  plain() { return 'x'; }
}
"""


def test_nest_static_redirect(tmp_path):
    (tmp_path / "c.controller.ts").write_text(SRC, encoding="utf-8")
    routes = inventory(str(tmp_path))["routes"]
    assert [r[2] for r in routes if r[0] == "nest"] == ["/docs/old", "/docs/home", "/docs/plain"]
    out = render(routes, "t", src_root=str(tmp_path))
    assert "ActionReply::redirect(301, \"/docs/new\")" in out
    assert "ActionReply::redirect(302, \"https://example.com\")" in out
    assert "TODO: port GET /docs/plain" in out
