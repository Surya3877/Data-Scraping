import asyncio
from crawl4ai import *

async def exsave(year: int):
    async with AsyncWebCrawler() as crawler:
        result = await crawler.arun(
            url=f"https://en.wikipedia.org/wiki/List_of_Hindi_films_of_{year}"
        )
        
        # Save the output as a file
        output_file = f"output_{year}.md"
        with open(output_file, "w", encoding="utf-8") as f:
            f.write(result.markdown)

        print(f"Scraped content saved to {output_file}")

# if __name__ == "__main__":
    # asyncio.run(main(1952))