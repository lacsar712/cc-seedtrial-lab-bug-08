export const auditView = `
<section class="view" v-if="tab===7">
  <header class="view-head"><h2>操作审计</h2><p class="muted">动作留痕与字段变更；升正与争用须可逐条核对</p></header>
  <div class="panel">
    <p class="hint">升正动作为「草案升正」，其回执含草案号与正式号核对；争用败方只留「争用失败」痕，不得写正式册。</p>
  </div>
  <div class="grid-2">
    <div class="panel">
      <h3>审计日志</h3>
      <table class="data-table">
        <thead><tr><th>动作</th><th>目标</th><th>操作者</th><th>时刻</th></tr></thead>
        <tbody>
          <tr v-for="a in audits" :key="a.id" :class="a.action==='争用失败'?'contention':''">
            <td>
              <span class="pill bad" v-if="a.action==='争用失败'">争用失败</span>
              <span v-else>{{ a.action }}</span>
            </td>
            <td>{{ a.target }}</td><td>{{ a.actor }}</td><td class="muted">{{ a.created_at }}</td>
          </tr>
        </tbody>
      </table>
    </div>
    <div class="panel">
      <h3>变更历史</h3>
      <table class="data-table">
        <thead><tr><th>表</th><th>字段</th><th>旧→新</th><th>操作者</th></tr></thead>
        <tbody>
          <tr v-for="h in history" :key="h.id">
            <td>{{ h.table_name }}</td><td>{{ h.field }}</td>
            <td class="muted">{{ h.old_value }} → {{ h.new_value }}</td><td>{{ h.actor }}</td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>
</section>`;
