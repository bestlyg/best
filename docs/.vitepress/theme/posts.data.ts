import { createContentLoader } from "vitepress";

export default createContentLoader("blog/*.md", {
  transform(posts) {
    return posts
      .map(({ url, frontmatter: { title, date, description } }) => {
        if (
          !title ||
          !description ||
          typeof date !== "string" ||
          !/^\d{4}-\d{2}-\d{2}$/.test(date)
        ) {
          throw new Error(
            `${url} needs a title, description and quoted YYYY-MM-DD date`,
          );
        }
        return { url, title, date, description };
      })
      .sort((a, b) => b.date.localeCompare(a.date));
  },
});
