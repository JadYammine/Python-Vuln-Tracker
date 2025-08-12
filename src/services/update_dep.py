import asyncio
import logging
from typing import List, Tuple
from concurrent.futures import ThreadPoolExecutor
import time

from .osv_client import OSVClient
from ..infra.storage import dep_index
from ..domain.dependency import Vulnerability

logger = logging.getLogger(__name__)

osv_client = OSVClient()

async def update_dep():

    
    while(True):
        deps_tuples = [(dep.name,dep.version) for dep in dep_index.all()]
        logger.info("Running update_dep")
        try:
            # Batch query with timeout
            ids_map = await asyncio.wait_for(
                osv_client.batch_query(deps_tuples),
                timeout=60  # 60 second timeout
            )
            
            # Fetch unique vuln-IDs concurrently with chunking
            uniq_ids = {vid for vids in ids_map.values() for vid in vids}
            logger.info(f"Found {len(uniq_ids)} unique vulnerabilities to fetch")
            
            # Process vulnerability details in chunks to avoid overwhelming the API
            chunk_size = 20
            detail_map = {}
            
            for i in range(0, len(uniq_ids), chunk_size):
                chunk = list(uniq_ids)[i:i + chunk_size]
                tasks = [osv_client.vuln_detail(vid) for vid in chunk]
                
                try:
                    chunk_results = await asyncio.wait_for(
                        asyncio.gather(*tasks, return_exceptions=True),
                        timeout=30
                    )
                    
                    # Handle any exceptions in the chunk
                    for vid, result in zip(chunk, chunk_results):
                        if isinstance(result, Exception):
                            logger.warning(f"Failed to fetch vuln {vid}: {result}")
                            # Create a fallback vulnerability
                            detail_map[vid] = Vulnerability(
                                id=vid,
                                summary="Error fetching details",
                                severity=None,
                                references=[]
                            )
                        else:
                            detail_map[vid] = result
                    
                    # Small delay between chunks to be respectful to the API
                    if i + chunk_size < len(uniq_ids):
                        await asyncio.sleep(0.1)
                        
                except asyncio.TimeoutError:
                    logger.error(f"Timeout fetching vulnerability details chunk {i//chunk_size}")
                    continue
            
            # Attach vulnerability objects to dependencies
            for dep in dep_index.all():
                vids = ids_map.get(f"{dep.name}=={dep.version}", [])
                dep.vulnerabilities = [detail_map.get(vid) for vid in vids if vid in detail_map]

                # Add to global index once populated
                dep_index.update(dep)
        except Exception:
            raise
            print("update dep Failed.")


        await asyncio.sleep(10)

def update_dep_wrapper():
    asyncio.run(update_dep())