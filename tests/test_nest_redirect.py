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
    assert "TODO: port GET /docs/plain" not in out  # a literal return is converted too


def test_nest_literal_return_and_httpcode(tmp_path):
    src = """@Controller('api')
export class A {
  @Get('hi')
  hi() { return 'hello'; }
  @Post('make')
  @HttpCode(202)
  make() { return { ok: true }; }
  @Post('mk2')
  mk2() { return { ok: 1 }; }
}
"""
    (tmp_path / "a.controller.ts").write_text(src, encoding="utf-8")
    routes = inventory(str(tmp_path))["routes"]
    out = render(routes, "t", src_root=str(tmp_path))
    assert "TODO: port" not in out, out
    assert "202" in out and "201" in out and "hello" in out


def test_nest_param_and_query(tmp_path):
    src = """@Controller('u')
export class U {
  @Get(':id')
  one(@Param('id') id: string) { return { id }; }
  @Get('name/:n')
  nm(@Param('n') n: string) { return n; }
  @Get('bad/:id')
  bad(@Body() b: any) { return 'x'; }
}
"""
    (tmp_path / "u.controller.ts").write_text(src, encoding="utf-8")
    routes = inventory(str(tmp_path))["routes"]
    out = render(routes, "t", src_root=str(tmp_path))
    assert "TODO: port GET /u/:id" not in out and "@@" not in out, out
    assert "TODO: port GET /u/name/:n" not in out, out
    assert "TODO: port GET /u/bad/:id" in out


def test_nest_body_field(tmp_path):
    src = """@Controller('b')
export class B {
  @Post('hello')
  hello(@Body('name') name: string) { return { name }; }
}
"""
    (tmp_path / "b.controller.ts").write_text(src, encoding="utf-8")
    routes = inventory(str(tmp_path))["routes"]
    out = render(routes, "t", src_root=str(tmp_path))
    assert "TODO: port POST /b/hello" not in out and "@@" not in out, out


def test_nest_body_dto_fields(tmp_path):
    src = """@Controller('d')
export class D {
  @Post('add')
  add(@Body() dto: AddDto) { return { sum: dto.a, who: dto.name }; }
  @Post('echo')
  echo(@Body() dto: AddDto) { return dto; }
}
"""
    (tmp_path / "d.controller.ts").write_text(src, encoding="utf-8")
    routes = inventory(str(tmp_path))["routes"]
    out = render(routes, "t", src_root=str(tmp_path))
    assert "TODO: port POST /d/add" not in out and "@@" not in out, out
    assert "TODO: port POST /d/echo" in out
