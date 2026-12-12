def test_signed_out_visitor_gets_the_catalog_frame_with_current_nav(client):
    response = client.get("/components/")

    assert response.status_code == 200
    html = response.content.decode()
    assert 'src="/static/storybook/index.html"' in html
    assert '<summary class="is-current">Design</summary>' in html
    assert 'href="/components/" class="is-current" aria-current="page"' in html
