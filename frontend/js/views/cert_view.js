export const certView = `
<section class="view" v-if="tab===5">
  <header class="view-head"><h2>审定证书</h2><p class="muted">正式证须已封存 DUS；可先落影子草案再升正</p></header>
  <details class="help-block">
    <summary>落库路径说明</summary>
    <p>甲路径把封存校验与正式证插入捆在同一事务，不齐套则正式证表不增行。</p>
    <p>乙路径只写独立影子草案，升正前正式表不动；升正时服务端同事务删草案并独留正式行。</p>
    <p>升正后同一品种不得同时残留草案与正式双影；正式号与草案号须可逐条核对。</p>
  </details>
  <div class="panel" v-if="dualShadowPairs.length">
    <h3>双影未消：草案残留 / 正式号撕裂</h3>
    <p class="hint">以下季·品种同时存在影子草案与正式行，属升正漏删残留，须复核后再升正或清理。</p>
    <ul class="plain-list">
      <li v-for="p in dualShadowPairs" :key="p.season_id + '-' + p.variety_id">
        <span class="pill warn">双影</span>
        季 {{ p.season_id }} · 品种 {{ p.variety_id }} — 草案 {{ p.draft_n }} / 正式 {{ p.formal_n }}
      </li>
    </ul>
  </div>
  <div class="panel" v-if="canDispatch">
    <div class="toolbar">
      <select v-model.number="certForm.season_id"><option v-for="s in seasons" :key="s.id" :value="s.id">{{ s.code }}</option></select>
      <select v-model.number="certForm.variety_id"><option v-for="v in varieties" :key="v.id" :value="v.id">{{ v.name }}</option></select>
      <input v-model="certForm.conclusion" placeholder="审定结论" style="min-width:180px" />
      <button class="btn" @click="draftCert">写草案</button>
      <button class="btn accent" @click="postFormalCert">正式发证</button>
      <button class="btn" @click="promoteCert">升正草案</button>
    </div>
    <p class="hint">未封存 DUS 时正式发证不得落正式行；草案可先落影子，升正后正式区只留正式行、草案同步消影。</p>
  </div>
  <table class="data-table stripe">
    <thead><tr><th>证号</th><th>季</th><th>品种</th><th>性质</th><th>结论</th><th>核对</th><th>开立人</th></tr></thead>
    <tbody>
      <tr v-for="c in certificates" :key="c.id" :class="c.cert_kind">
        <td>{{ c.cert_no || '—' }}</td><td>{{ c.season_code }}</td><td>{{ c.variety_name }}</td>
        <td>
          <span class="pill" :class="c.cert_kind==='formal'?'ok':(c.cert_kind==='voided'?'warn':'warn')">
            {{ c.kind_label || (c.cert_kind==='formal'?'正式证':(c.cert_kind==='draft'?'影子草案':'已作废')) }}
          </span>
        </td>
        <td>{{ c.conclusion }}</td>
        <td>
          <span class="pill bad" v-if="c.dual_shadow">双影残留</span>
          <span class="pill ok" v-else-if="c.cert_kind==='formal' && c.cert_no">正式号在位</span>
          <span class="muted" v-else>—</span>
        </td>
        <td class="muted">{{ c.created_by }}</td>
      </tr>
    </tbody>
  </table>
</section>`;
