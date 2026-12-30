# Round 22: the story intro plays on the very first launch of a fresh browser profile. Every older test starts from a fresh profile and
# expects the title screen, so importing this module marks the intro as already seen in every new browser context.
# (test_round22.py does NOT import it: it tests the first-launch behaviour itself.)
from playwright.async_api import Browser
_orig_new_context = Browser.new_context
async def _new_context(self, *a, **k):
    ctx = await _orig_new_context(self, *a, **k)
    await ctx.add_init_script("try { localStorage.setItem('maidrunIntroSeen', '1'); localStorage.setItem('maidrunStartAsked', '1'); localStorage.setItem('maidrunTutorialDone', '1'); } catch (e) {}")
    return ctx
Browser.new_context = _new_context

# Browser.new_page() builds its context through the driver, not through new_context(), so it needs the same treatment.
async def _new_page(self, **k):
    ctx = await self.new_context(**k)
    return await ctx.new_page()
Browser.new_page = _new_page

