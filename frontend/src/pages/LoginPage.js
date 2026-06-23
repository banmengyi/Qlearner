import { reactive, ref } from "vue";
import { useRouter, RouterLink } from "vue-router";
import { api } from "../api.js";
import { consumePostLoginRedirect, setAuth } from "../auth.js";

export default {
  name: "LoginPage",
  components: { RouterLink },
  setup() {
    const router = useRouter();
    const form = reactive({ username: "", password: "" });
    const msg = ref("");
    const loading = ref(false);

    const submit = async () => {
      if (loading.value) return;
      loading.value = true;
      msg.value = "";
      try {
        const r = await api("/auth/login", { method: "POST", body: JSON.stringify(form) });
        if (r.code === 0) {
          setAuth(r.data.token, r.data.user.username);
          router.push(consumePostLoginRedirect());
        } else {
          msg.value = r.message || "登录失败，请检查账号信息";
        }
      } catch (error) {
        console.error("login failed:", error);
        msg.value = error.message || "服务暂时异常，请稍后重试";
      } finally {
        loading.value = false;
      }
    };

    return { form, msg, submit, loading };
  },
  template: `
    <div class="auth-page">
      <div class="auth-bg-grid"></div>
      <section class="auth-panel product-auth-panel">
        <div class="auth-intro">
          <div class="brand-lockup">
            <div class="brand-mark large">Q</div>
            <div>
              <p class="eyebrow">Qlearner</p>
              <h1>基于课程资料的 AI 学习助手</h1>
            </div>
          </div>
          <p class="hero-copy">
            上传课程 PDF 后，围绕课件提问、沉淀错题、规划复习，并用学习历史回看自己的知识掌握状态。
          </p>
          <div class="feature-list">
            <div class="feature-item"><span>01</span><strong>资料问答</strong><small>从课件中检索依据再回答</small></div>
            <div class="feature-item"><span>02</span><strong>错题整理</strong><small>把薄弱点转成复习资产</small></div>
            <div class="feature-item"><span>03</span><strong>复习记录</strong><small>按时间线观察学习节奏</small></div>
          </div>
          <div class="anime-assistant auth-assistant" aria-hidden="true">
            <div class="assistant-halo"></div>
            <div class="assistant-head">
              <span class="assistant-bang"></span>
              <span class="assistant-face"></span>
            </div>
            <div class="assistant-body"></div>
            <div class="assistant-bubble">今天从哪门课开始？</div>
          </div>
        </div>

        <div class="auth-form-card">
          <div class="form-title">
            <p class="eyebrow">Welcome back</p>
            <h2>登录账号</h2>
            <p class="muted">继续使用你的课程知识库与学习记录。</p>
          </div>
          <div class="auth-form">
            <label class="field">
              <span>用户名</span>
              <input v-model="form.username" placeholder="输入用户名" autocomplete="username" />
            </label>
            <label class="field">
              <span>密码</span>
              <input v-model="form.password" type="password" placeholder="输入密码" autocomplete="current-password" @keydown.enter="submit" />
            </label>
            <p v-if="msg" class="form-error">{{ msg }}</p>
            <button class="btn btn-primary btn-wide" @click="submit" :disabled="loading">
              <span v-if="loading" class="spinner"></span>
              {{ loading ? '登录中...' : '登录 Qlearner' }}
            </button>
            <RouterLink class="auth-secondary-action" to="/register">没有账号？创建一个学习空间</RouterLink>
          </div>
        </div>
      </section>
    </div>
  `,
};
