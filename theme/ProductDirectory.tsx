import { withBase } from "@rspress/core/runtime";
import { products } from "./products";
import "./products.css";

export function Arrow() {
  return (
    <svg
      aria-hidden="true"
      width="18"
      height="18"
      viewBox="0 0 20 20"
      fill="none"
    >
      <path
        d="M3 10h13m-6-6 6 6-6 6"
        stroke="currentColor"
        strokeWidth="1.7"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}

export default function ProductDirectory() {
  return (
    <main className="best-directory">
      <header>
        <h1>Best 开发工具集</h1>
        <p>
          为 Agent 组织文件、执行代码和管理记忆。选择你需要的能力，用 Python 或 TypeScript
          接入。
        </p>
      </header>
      <div className="best-products">
        {products.map(({ name, type, description, path, guide }) => (
          <article key={path} className={"product-" + path.slice(1)}>
            <div className="product-art" aria-hidden="true">
              <img src={withBase(path + ".svg")} alt="" />
            </div>
            <div className="product-body">
              <h2>
                <a href={withBase(path)}>{name}</a>
                <span>{type}</span>
              </h2>
              <p>{description}</p>
              <div className="product-links">
                <a href={withBase(path)} aria-label={"了解 " + name}>
                  产品介绍 <Arrow />
                </a>
                <a href={withBase(guide)} aria-label={name + " 快速开始"}>
                  快速开始
                </a>
              </div>
            </div>
          </article>
        ))}
      </div>
      <a className="best-together" href={withBase("/vfs/sandbox")}>
        <svg
          aria-hidden="true"
          width="36"
          height="28"
          viewBox="0 0 36 28"
          fill="none"
          strokeWidth="2.1"
          strokeLinecap="round"
        >
          <path
            d="M16 20h-5a7 7 0 0 1 0-14h5a7 7 0 0 1 6 3.4"
            stroke="#119886"
          />
          <path
            d="M20 6h5a7 7 0 0 1 0 14h-5a7 7 0 0 1-6-3.4M13 13h10"
            stroke="#4283fa"
          />
        </svg>
        <div>
          <strong>组合使用</strong>
          <span>
            将 BestVFS 的文件树交给 BestSandbox 会话，沿用已有的卷和访问权限。
          </span>
        </div>
        <Arrow />
      </a>
    </main>
  );
}
