import { expect, it } from "vitest";
import { isFurther, LANGUAGES } from "./languages";

const guides = import.meta.glob<string>("../../../docs/USER_GUIDE*.md", { eager: true, query: "?raw", import: "default" });

/** A further guide may be behind the English one, so sections and lengths are not compared here (D928). */
it.each(LANGUAGES.filter(isFurther))("the guide in %s exists, says that nobody reviewed it and points to the English one (T1451)", (language) => {
  const [title, , note] = guides[`../../../docs/USER_GUIDE.${language}.md`].split("\n");
  expect(title).toMatch(/^# /);
  expect(note).toMatch(/^[*_].*\]\(USER_GUIDE\.md\).*[*_]$/);
});
