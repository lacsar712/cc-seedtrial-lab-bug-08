export const overviewView = `
<section class="view" v-if="tab===0">
  <header class="view-head"><h2>审定总览</h2><p class="muted">试验季 · 小区 · DUS · 证书同源计数</p></header>
  <div class="cards">
    <div class="card"><div class="k">试验季</div><div class="v">{{ overview.seasons }}</div></div>
    <div class="card"><div class="k">小区</div><div class="v">{{ overview.plots }}</div></div>
    <div class="card"><div class="k">性状行</div><div class="v">{{ overview.phenotype_rows }}</div></div>
    <div class="card"><div class="k">DUS已封</div><div class="v">{{ overview.dus_sealed }}</div></div>
    <div class="card"><div class="k">正式证</div><div class="v">{{ overview.certs_formal }}</div></div>
    <div class="card"><div class="k">草案证</div><div class="v">{{ overview.certs_draft }}</div></div>
    <div class="card"><div class="k">{{ overview.paint_title || "口径灯" }}</div>
      <div class="v" :class="overview.dual_shadow_clean ? '' : 'bad-lamp'">
        {{ (overview.paint_chip && overview.paint_chip.chip) || "—" }}
      </div>
    </div>
  </div>
  <div class="panel" v-if="dualShadowPairs && dualShadowPairs.length">
    <h3>双影未净：升正漏删草案残留</h3>
    <p class="hint">正式册仍有草案与正式并存的季·品种，口径灯不得报「口径已齐」。</p>
    <ul class="plain-list">
      <li v-for="p in dualShadowPairs" :key="p.season_id + '-' + p.variety_id">
        季 {{ p.season_id }} · 品种 {{ p.variety_id }} — 草案 {{ p.draft_n }} / 正式 {{ p.formal_n }}
      </li>
    </ul>
  </div>
  <div class="panel">
    <h3>当前试验季看板</h3>
    <div class="toolbar">
      <select v-model.number="selectedSeason"><option v-for="s in seasons" :key="s.id" :value="s.id">{{ s.code }} · {{ s.crop }}</option></select>
      <button class="btn" @click="loadSeasonBoard">刷新</button>
    </div>
    <p class="muted" v-if="seasonBoard">入试 {{ seasonBoard.entries }} · 小区 {{ seasonBoard.plots }} · DUS {{ formatMap(seasonBoard.dus_by_status) }} · 证书 {{ formatMap(seasonBoard.certs_by_kind) }}</p>
  </div>
</section>`;
