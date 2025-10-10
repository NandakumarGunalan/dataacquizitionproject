import asyncio
import os
from fastapi import FastAPI
from fastapi.responses import FileResponse
from .routers import scrape_alz_programs
from .routers import merge_dataset, fetch_acs, fetch_cdc
from playwright.async_api import async_playwright

app = FastAPI()
app.include_router(scrape_alz_programs.router)
app.include_router(merge_dataset.router)
app.include_router(fetch_acs.router)
app.include_router(fetch_cdc.router)


@app.put("/refresh_data")
async def refresh_data():
    async with asyncio.TaskGroup() as tg:
        alz = tg.create_task(scrape_alz_programs.scrape_alz_programs())
        acs = tg.create_task(fetch_acs.fetch_acs())
        cdc = tg.create_task(fetch_cdc.fetch_cdc())
    await merge_dataset.write_merged()


@app.get("/get_master")
async def get_master_csv():
    if not os.path.exists(merge_dataset.OUT_PATH):
        await refresh_data()
    file_name = merge_dataset.OUT_PATH.split("/")[-1]
    return FileResponse(
        path=merge_dataset.OUT_PATH, filename=file_name, media_type="text/csv"
    )


@app.get("/get_mortality")
async def get_mortality_data():
    filepath = "data_raw/data-table.csv"
    url = "https://www.cdc.gov/nchs/state-stats/deaths/alzheimers.html"
    if not os.path.exists(filepath):
        async with async_playwright() as p:
            browser = await p.chromium.launch()
            context = await browser.new_context(accept_downloads=True)
            page = await context.new_page()
            await page.goto(url)
            async with page.expect_download() as download_info:
                await page.get_by_label(
                    "Download this data in a CSV file format."
                ).click()
            download = await download_info.value
            await download.save_as(filepath)
            await context.close()
            await browser.close()
    return FileResponse(path=filepath, filename="data-table.csv", media_type="text/csv")
