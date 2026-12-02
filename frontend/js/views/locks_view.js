export const locksView = `
<section class="view" v-if="tab===6">
  <header class="view-head"><h2>争用锁</h2><p class="muted">发证互斥占位；升正口「草案升正互斥」按季·品种占位</p></header>
  <div class="panel">
    <p class="hint">升正占位键形如「草案升正互斥:季:品种」。两路同键升正只允许一路成功，败方只留争用痕，正式册不得因争用写入双影。</p>
  </div>
  <div class="toolbar" v-if="canDispatch">
    <input v-model="lockKey" placeholder="锁键 cert:season:variety" />
    <button class="btn accent" @click="acquireLock">获取</button>
    <button class="btn" @click="releaseLock">释放</button>
  </div>
  <table class="data-table">
    <thead><tr><th>键</th><th>持有人</th><th>获取时刻</th><th>TTL</th><th>类型</th></tr></thead>
    <tbody>
      <tr v-for="l in locks" :key="l.lock_key">
        <td>{{ l.lock_key }}</td><td>{{ l.holder }}</td><td>{{ l.acquired_at }}</td><td class="num">{{ l.ttl_seconds }}</td>
        <td>
          <span class="pill warn" v-if="String(l.lock_key).indexOf('草案升正互斥')===0">升正占位</span>
          <span class="muted" v-else>普通锁</span>
        </td>
      </tr>
    </tbody>
  </table>
</section>`;
