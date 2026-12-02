"""Delete an older managed APK, preserving the latest release per region and channel."""
import os
import re
import urllib.error


def release_group(release):
    tag = release.get('tag_name') or ''
    region = 'cn' if tag.startswith(('apk-stable-cn.', 'apk-beta-cn.')) else 'us'
    return region, bool(release.get('prerelease'))


def has_downloadable_apk(release):
    assets = [asset for asset in release.get('assets', [])
              if asset.get('state') == 'uploaded' and asset.get('size', 0) > 0
              and asset.get('name', '').lower().endswith('.apk')]
    return not release.get('draft') and release.get('published_at') and len(assets) == 1


def delete_release(request, root, release_id):
    if not re.fullmatch(r'[1-9][0-9]{0,15}', str(release_id)):
        raise ValueError('Invalid release ID')
    path = root + '/releases/' + str(release_id)
    try:
        target = request('GET', path)
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return
        raise
    if not re.fullmatch(r'apk-(stable|beta)-.+', target.get('tag_name', '')) or not re.search(r'<!-- fibocom-upload:[a-f0-9-]{36} sha256:[a-f0-9]{64} -->', target.get('body') or ''):
        raise ValueError('Only website-managed APK releases may be deleted')
    if not has_downloadable_apk(target):
        raise ValueError('Only published APK releases may be deleted')
    group = release_group(target)
    target_order = (target['published_at'], int(release_id))
    for page in range(1, 1001):
        batch = request('GET', f'{root}/releases?per_page=100&page={page}')
        if any(release_group(row) == group and has_downloadable_apk(row)
               and (row['published_at'], row['id']) > target_order for row in batch):
            request('DELETE', path)
            return
        if len(batch) < 100:
            raise ValueError('Latest APK in this region and channel cannot be deleted')
    raise ValueError('Cannot verify latest release')


if __name__ == '__main__':
    from publish_apk import GitHub
    github = GitHub()
    delete_release(github.request, github.root, os.environ['DELETE_RELEASE_ID'])
    print('Older APK release deletion completed.')
