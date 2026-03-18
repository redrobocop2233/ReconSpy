import requests
import argparse
import json
import re
import sys
import os
import time
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed
from bs4 import BeautifulSoup
from collections import defaultdict

# Try to import figlet for banner
try:
    import pyfiglet
    FIGLET_AVAILABLE = True
except ImportError:
    FIGLET_AVAILABLE = False

__version__ = "1.0.0"
__author__ = "Security Researcher"
__license__ = "MIT"

class ReconSpy:
    """Main ReconSpy class for OSINT username investigation"""
    
    def __init__(self, username, threads=10, timeout=5):
        self.username = username
        self.threads = min(threads, 20)  # Cap threads
        self.timeout = timeout
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        })
        self.start_time = time.time()
        
        # Results storage
        self.found_profiles = {}  # platform -> url
        self.profile_data = {}     # platform -> details
        self.emails_found = set()  # all unique emails
        self.relationships = {
            'followers': [],
            'following': [],
            'mutual': [],
            'mentions': defaultdict(list)
        }
        
        # Platforms to scan (with proper URLs)
        self.platforms = {
            'GitHub': f'https://github.com/{username}',
            'Twitter': f'https://twitter.com/{username}',
            'Instagram': f'https://www.instagram.com/{username}/',
            'Reddit': f'https://www.reddit.com/user/{username}',
            'YouTube': f'https://www.youtube.com/@{username}',
            'Twitch': f'https://www.twitch.tv/{username}',
            'TikTok': f'https://www.tiktok.com/@{username}',
            'Telegram': f'https://t.me/{username}',
            'Steam': f'https://steamcommunity.com/id/{username}',
            'Spotify': f'https://open.spotify.com/user/{username}',
            'Medium': f'https://medium.com/@{username}',
            'GitLab': f'https://gitlab.com/{username}',
            'HackerNews': f'https://news.ycombinator.com/user?id={username}',
            'Patreon': f'https://www.patreon.com/{username}',
            'Keybase': f'https://keybase.io/{username}',
            'Pinterest': f'https://www.pinterest.com/{username}',
            'Tumblr': f'https://{username}.tumblr.com',
            'SoundCloud': f'https://soundcloud.com/{username}',
            'DeviantArt': f'https://www.deviantart.com/{username}',
            'Flickr': f'https://www.flickr.com/people/{username}',
            'BitBucket': f'https://bitbucket.org/{username}',
            'Codepen': f'https://codepen.io/{username}',
            'ProductHunt': f'https://www.producthunt.com/@{username}',
            'Behance': f'https://www.behance.net/{username}'
        }
    
    def banner(self):
        """Display tool banner"""
        if FIGLET_AVAILABLE:
            banner = pyfiglet.figlet_format("ReconSpy", font="slant")
            print(f"\033[96m{banner}\033[0m")
        else:
            print("\n" + "="*70)
            print("                    ReconSpy v1.0")
            print("="*70)
        
        print("\033[93m" + "="*70 + "\033[0m")
        print("\033[97mOSINT Username Investigation Tool - Get Profile Links\033[0m")
        print(f"\033[97mVersion: {__version__} | Author: {__author__}\033[0m")
        print("\033[93m" + "="*70 + "\033[0m\n")
    
    def check_platform(self, platform, url):
        """Check if username exists on platform"""
        try:
            resp = self.session.get(url, timeout=self.timeout, allow_redirects=True)
            if resp.status_code == 200:
                # Quick check for not found pages
                soup = BeautifulSoup(resp.text, 'html.parser')
                text = soup.get_text().lower()[:300]
                title = soup.title.string.lower() if soup.title else ""
                
                not_found_phrases = ['not found', '404', 'doesn\'t exist', 
                                    'page not found', 'user not found']
                
                for phrase in not_found_phrases:
                    if phrase in text or phrase in title:
                        return False
                return True
            return False
        except:
            return False
    
    def extract_emails(self, text):
        """Extract emails from text"""
        if not text or not isinstance(text, str):
            return []
        emails = re.findall(r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}', text)
        return list(set(emails))
    
    def extract_mentions(self, text):
        """Extract @mentions from text"""
        if not text or not isinstance(text, str):
            return []
        mentions = re.findall(r'@(\w+)', text)
        return list(set([m for m in mentions if len(m) > 2 and not m.isdigit()]))[:10]
    
    def analyze_profile(self, platform, url):
        """Extract data from profile"""
        data = {
            'emails': [],
            'mentions': [],
            'name': '',
            'bio': '',
            'url': url
        }
        
        try:
            resp = self.session.get(url, timeout=self.timeout)
            soup = BeautifulSoup(resp.text, 'html.parser')
            
            # Extract emails
            data['emails'] = self.extract_emails(resp.text)
            for email in data['emails']:
                self.emails_found.add(email)
            
            # Extract mentions
            data['mentions'] = self.extract_mentions(resp.text)
            for mention in data['mentions']:
                self.relationships['mentions'][mention].append(platform)
            
            # Extract name/bio from meta tags
            meta_desc = soup.find('meta', {'name': 'description'})
            if meta_desc and meta_desc.get('content'):
                data['bio'] = meta_desc.get('content')[:100]
            
            meta_title = soup.find('meta', {'property': 'og:title'})
            if meta_title and meta_title.get('content'):
                data['name'] = meta_title.get('content')
            
            # GitHub specific extraction
            if platform == 'GitHub':
                name_tag = soup.find('span', {'class': 'p-name'})
                if name_tag:
                    data['name'] = name_tag.text.strip()
                
                bio_tag = soup.find('div', {'class': 'p-note'})
                if bio_tag:
                    data['bio'] = bio_tag.text.strip()[:100]
        
        except Exception:
            pass
        
        return data
    
    def get_github_relationships(self):
        """Get GitHub followers/following"""
        github_url = self.found_profiles.get('GitHub')
        if not github_url:
            return
        
        print("\n  \033[96m→\033[0m Fetching GitHub relationships...")
        
        # Get followers
        try:
            url = f"https://github.com/{self.username}?tab=followers"
            resp = self.session.get(url, timeout=self.timeout)
            soup = BeautifulSoup(resp.text, 'html.parser')
            
            followers = []
            for link in soup.find_all('a', {'class': 'Link--secondary'})[:15]:
                name = link.text.strip()
                if name and name != self.username:
                    followers.append({
                        'username': name,
                        'url': f'https://github.com/{name}'
                    })
            self.relationships['followers'] = followers
            print(f"    \033[92m✓\033[0m Found {len(followers)} followers")
        except:
            print(f"    \033[91m✗\033[0m Could not fetch followers")
        
        # Get following
        try:
            url = f"https://github.com/{self.username}?tab=following"
            resp = self.session.get(url, timeout=self.timeout)
            soup = BeautifulSoup(resp.text, 'html.parser')
            
            following = []
            for link in soup.find_all('a', {'class': 'Link--secondary'})[:15]:
                name = link.text.strip()
                if name and name != self.username:
                    following.append({
                        'username': name,
                        'url': f'https://github.com/{name}'
                    })
            self.relationships['following'] = following
            print(f"    \033[92m✓\033[0m Found {len(following)} following")
        except:
            print(f"    \033[91m✗\033[0m Could not fetch following")
        
        # Find mutual
        follower_set = {f['username'] for f in self.relationships['followers']}
        following_set = {f['username'] for f in self.relationships['following']}
        mutual_users = follower_set & following_set
        
        self.relationships['mutual'] = [
            {'username': u, 'url': f'https://github.com/{u}'} 
            for u in mutual_users
        ]
        
        if mutual_users:
            print(f"    \033[93m✓\033[0m Found {len(mutual_users)} mutual connections")
    
    def calculate_risk(self):
        """Calculate risk score"""
        score = 0
        score += min(len(self.found_profiles) * 3, 30)
        score += min(len(self.emails_found) * 10, 40)
        score += min(len(self.relationships['followers']) + len(self.relationships['following']), 20)
        score += min(len(self.relationships['mutual']) * 2, 10)
        return min(score, 100)
    
    def display_profile_links(self):
        """Display all found profile links"""
        print("\n\033[95m┌─[ FOUND PROFILES ]────────────────\033[0m")
        print(f"\033[95m│\033[0m")
        
        # Sort platforms alphabetically
        for platform in sorted(self.found_profiles.keys()):
            url = self.found_profiles[platform]
            print(f"\033[95m│\033[0m  \033[92m✓\033[0m \033[97m{platform}:\033[0m")
            print(f"\033[95m│\033[0m    \033[94m{url}\033[0m")
        
        print(f"\033[95m│\033[0m")
        print(f"\033[95m└─ Total: \033[93m{len(self.found_profiles)}\033[95m profiles\033[0m")
    
    def run(self):
        """Main execution"""
        self.banner()
        print(f"\n\033[97mTarget:\033[0m \033[93m{self.username}\033[0m")
        print(f"\033[97mThreads:\033[0m {self.threads}")
        print(f"\033[97mTimeout:\033[0m {self.timeout}s\n")
        
        # Phase 1: Find profiles
        print("\033[95m┌─[ PHASE 1 ]─ Scanning Platforms\033[0m")
        print("\033[95m│\033[0m")
        
        with ThreadPoolExecutor(max_workers=self.threads) as executor:
            futures = {executor.submit(self.check_platform, p, u): p for p, u in self.platforms.items()}
            
            completed = 0
            for future in as_completed(futures):
                completed += 1
                platform = futures[future]
                exists = future.result()
                
                # Progress
                print(f"\033[95m│\033[0m  \033[90m[{completed}/{len(self.platforms)}]\033[0m ", end='')
                
                if exists:
                    self.found_profiles[platform] = self.platforms[platform]
                    print(f"\033[92m✓ Found on {platform}\033[0m")
                else:
                    print(f"\033[90m- {platform}\033[0m")
        
        if not self.found_profiles:
            print("\n\033[91m✗ No profiles found. Exiting.\033[0m")
            return False
        
        # Display all profile links
        self.display_profile_links()
        
        # Phase 2: Extract data
        print("\n\033[95m┌─[ PHASE 2 ]─ Extracting Intelligence\033[0m")
        print("\033[95m│\033[0m")
        
        for platform, url in self.found_profiles.items():
            print(f"\033[95m│\033[0m  \033[96m→\033[0m Analyzing {platform}...")
            data = self.analyze_profile(platform, url)
            self.profile_data[platform] = data
            
            if data['emails']:
                print(f"\033[95m│\033[0m    \033[92m✓\033[0m Found {len(data['emails'])} email(s)")
            if data['name']:
                print(f"\033[95m│\033[0m    \033[92m✓\033[0m Name: {data['name']}")
        
        # Phase 3: Relationships
        print("\n\033[95m┌─[ PHASE 3 ]─ Mapping Relationships\033[0m")
        print("\033[95m│\033[0m")
        self.get_github_relationships()
        
        # Results summary
        self.display_results()
        return True
    
    def display_results(self):
        """Display results summary"""
        print("\n\033[95m┌─[ INTELLIGENCE SUMMARY ]──────────\033[0m")
        print(f"\033[95m│\033[0m")
        
        # Emails
        if self.emails_found:
            print(f"\033[95m│\033[0m  \033[93m📧 Emails Found:\033[0m")
            for email in list(self.emails_found)[:5]:
                # Find sources
                sources = []
                for p, d in self.profile_data.items():
                    if email in d['emails']:
                        sources.append(p)
                src_str = f" \033[90m[on: {', '.join(sources)}]\033[0m" if sources else ""
                print(f"\033[95m│\033[0m    • {email}{src_str}")
            if len(self.emails_found) > 5:
                print(f"\033[95m│\033[0m    • ... and {len(self.emails_found)-5} more")
        else:
            print(f"\033[95m│\033[0m  \033[90m📧 No emails found\033[0m")
        
        # Mentions
        if self.relationships['mentions']:
            print(f"\n\033[95m│\033[0m  \033[93m👥 Top Mentioned Users:\033[0m")
            sorted_mentions = sorted(self.relationships['mentions'].items(), 
                                    key=lambda x: len(x[1]), reverse=True)[:5]
            for user, platforms in sorted_mentions:
                print(f"\033[95m│\033[0m    • @{user} \033[90m(on {len(platforms)} platforms)\033[0m")
        
        # GitHub connections
        if self.relationships['followers'] or self.relationships['following']:
            print(f"\n\033[95m│\033[0m  \033[93m🐙 GitHub Connections:\033[0m")
            print(f"\033[95m│\033[0m    • Followers: {len(self.relationships['followers'])}")
            print(f"\033[95m│\033[0m    • Following: {len(self.relationships['following'])}")
            if self.relationships['mutual']:
                print(f"\033[95m│\033[0m    • Mutual: {len(self.relationships['mutual'])}")
                print(f"\033[95m│\033[0m    \033[90mFirst few:\033[0m")
                for mutual in self.relationships['mutual'][:3]:
                    print(f"\033[95m│\033[0m      - {mutual['username']}: {mutual['url']}")
        
        # Risk score
        risk = self.calculate_risk()
        risk_level = "HIGH" if risk >= 70 else "MEDIUM" if risk >= 40 else "LOW"
        risk_color = "\033[91m" if risk_level == "HIGH" else "\033[93m" if risk_level == "MEDIUM" else "\033[92m"
        
        print(f"\n\033[95m│\033[0m  \033[93m⚠️  Risk Assessment:\033[0m")
        print(f"\033[95m│\033[0m    Score: {risk}/100 {risk_color}[{risk_level}]\033[0m")
        
        # Time
        elapsed = time.time() - self.start_time
        print(f"\n\033[95m│\033[0m  \033[93m⏱️  Time:\033[0m {elapsed:.1f} seconds")
        
        print("\033[95m└────────────────────────────────────\033[0m\n")
    
    def save_results(self, filename=None):
        """Save results to JSON file"""
        if not filename:
            filename = f"reconspy_{self.username}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        
        output = {
            'username': self.username,
            'scan_time': datetime.now().isoformat(),
            'profiles_found': self.found_profiles,
            'emails_found': list(self.emails_found),
            'relationships': {
                'followers': self.relationships['followers'],
                'following': self.relationships['following'],
                'mutual': self.relationships['mutual'],
                'mentions': dict(self.relationships['mentions'])
            },
            'profile_details': self.profile_data,
            'risk_score': self.calculate_risk(),
            'risk_level': self.get_risk_level()
        }
        
        with open(f"{filename}.json", 'w', encoding='utf-8') as f:
            json.dump(output, f, indent=2)
        
        # Also save a simple text file with just the links
        with open(f"{filename}_links.txt", 'w', encoding='utf-8') as f:
            f.write(f"ReconSpy Profile Links for: {self.username}\n")
            f.write("="*50 + "\n\n")
            for platform, url in sorted(self.found_profiles.items()):
                f.write(f"{platform}: {url}\n")
        
        print(f"\n\033[92m✓ Results saved to: {filename}.json\033[0m")
        print(f"\033[92m✓ Links saved to: {filename}_links.txt\033[0m")
    
    def get_risk_level(self):
        """Get risk level string"""
        risk = self.calculate_risk()
        if risk >= 70:
            return "HIGH"
        elif risk >= 40:
            return "MEDIUM"
        else:
            return "LOW"

def main():
    parser = argparse.ArgumentParser(
        description='ReconSpy - OSINT Username Investigation Tool',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python reconspy.py johndoe
  python reconspy.py johndoe -t 20
  python reconspy.py johndoe -o my_scan
  python reconspy.py johndoe --timeout 10
        """
    )
    parser.add_argument('username', help='Username to investigate')
    parser.add_argument('-t', '--threads', type=int, default=10, 
                       help='Number of threads (default: 10, max: 20)')
    parser.add_argument('-o', '--output', help='Output filename (without extension)')
    parser.add_argument('--timeout', type=int, default=5, 
                       help='Request timeout in seconds (default: 5)')
    parser.add_argument('--no-color', action='store_true', 
                       help='Disable colored output')
    
    args = parser.parse_args()
    
    try:
        tool = ReconSpy(args.username, args.threads, args.timeout)
        success = tool.run()
        if success:
            tool.save_results(args.output)
    except KeyboardInterrupt:
        print("\n\n\033[93m⚠ Interrupted by user\033[0m")
        sys.exit(0)
    except Exception as e:
        print(f"\n\033[91m✗ Error: {e}\033[0m")
        sys.exit(1)

if __name__ == "__main__":
    main()