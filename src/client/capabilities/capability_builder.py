import sys
import pandas as pd

from client.capabilities.type import ServerCapabilities, ModuleCapability, EndpointCapability
from client.client import BrapiClient
from pathlib import Path


class CapabilityBuilder:
  @classmethod
  def from_server(cls, client: BrapiClient, server_name: str):
    serverinfo = client.fetch_serverinfo()
    result = serverinfo.get('result', {})
    calls = result.get('calls', []) or []

    metadata = pd.read_csv(Path(__file__).parent.parent / 'data' / 'metadata.csv')

    is_declared = True

    if not calls:
      # some breedbase instances (yambase, cassbase, musabase) refuses /serverinfo (Ex: https://yambase.org/brapi/v2/serverinfo)
      # without a login, and a server that is down answers nothing.
      # An empty list would make every tool refuse every request, even for logged-in users.
      # As we have all services in metadata.csv instead;
      # the database still decides per request (with each user's own login).
      sys.stderr.write(f'No service list from {server_name} /serverinfo; assuming all services in metadata.csv\n')

      is_declared = False

      calls = []
      for s in metadata['service']:  # search/studies/{searchResultsDbId}
        # its parameterized search route
        if s.startswith('search/') and '{' in s:
          # extract the base path before the param bracket
          base_search = s.split('/{')[0]
          calls.append({'service': base_search, 'methods': ['POST']})
          calls.append({'service': s, 'methods': ['GET']})
        # its a standard search route wihtout brackets
        elif s.startswith('search/') and '{' not in s:
          calls.append({'service': s, 'methods': ['POST']})
        else:
          calls.append({'service': s, 'methods': ['GET']})

    caps = ServerCapabilities(server_name=server_name, declared=is_declared)

    # Build modules dynamically as we discover them
    # modules: dict[str, ModuleCapability]
    modules = {}

    for call in calls:
      path = call.get('service', '').strip('/')
      if not path:
        continue

      methods = set(call.get('methods') or [])
      data_types = call.get('dataTypes') or []

      # Prefer category from metadata
      row = metadata.loc[metadata['service'] == path]
      if row.empty:
        category = None
        description = None
        input_schema = None
      else:
        category = row.iloc[0]['category']
        description = row.iloc[0]['description']
        input_schema = row.iloc[0]['dictionary_loc']

      if category:
        module = category.lower()
      else:
        module = 'other'

      # Ensure module exists
      if module and module not in modules:
        modules[module] = ModuleCapability(module)

      ep = EndpointCapability(
        path=path,
        methods=methods,
        data_types=data_types,
        module=module,
        description=description,
        input_schema=input_schema,
      )

      # register endpoint

      if path in caps.endpoints:
        caps.endpoints[path].methods.update(methods)
        continue  # move to next call since, the captability  obj already exists

      caps.endpoints[path] = ep

      if module:
        modules[module].endpoints[path] = ep

    # Assign modules to capability object
    caps.modules = modules
    return caps
