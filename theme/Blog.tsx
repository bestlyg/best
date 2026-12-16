import { useFrontmatter, withBase } from "@rspress/core/runtime";
import "./blog.css";

declare const __BLOG_POSTS__: {
  url: string;
  title: string;
  description: string;
  date: string;
}[];

export function PostDate() {
  const { frontmatter } = useFrontmatter();
  const date = String(frontmatter.date);
  return <time dateTime={date}>{date}</time>;
}

export default function Blog() {
  return (
    <>
      {__BLOG_POSTS__.map((post) => (
        <article key={post.url} className="blog-entry rp-not-doc">
          <time dateTime={post.date}>{post.date}</time>
          <h2>
            <a href={withBase(post.url)}>
              {post.title} <span aria-hidden="true">→</span>
            </a>
          </h2>
          <p>{post.description}</p>
        </article>
      ))}
    </>
  );
}
